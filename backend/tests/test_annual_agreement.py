"""验收标准 (6)：年度协议三数守恒（总量=已分配+剩余）、超额分配 422；
活动取消后 reclaim/transfer 需商务确认。"""
from conftest import EVENT_ID, EVENT2_ID


def _agreement(client, org, total=10):
    r = client.post("/annual-agreements",
                    json={"org_id": org["id"], "title": "年度协议（虚构）",
                          "total_quantity": total, "unit": "场次",
                          "amount_cents": 120000000, "currency": "CNY"})
    assert r.status_code == 201
    return r.json()


def _alloc(client, ag_id, event_id, qty):
    return client.post(f"/annual-agreements/{ag_id}/allocations",
                       json={"event_id": event_id, "quantity": qty})


def test_three_numbers_conserved(client, org):
    ag = _agreement(client, org)
    assert _alloc(client, ag["id"], EVENT_ID, 3).status_code == 201
    assert _alloc(client, ag["id"], EVENT2_ID, 2).status_code == 201
    detail = client.get(f"/annual-agreements/{ag['id']}").json()
    assert detail["total_quantity"] == 10
    assert detail["allocated_quantity"] == 5
    assert detail["remaining_quantity"] == 5
    assert detail["total_quantity"] == detail["allocated_quantity"] + detail["remaining_quantity"]


def test_over_allocation_422(client, org):
    ag = _agreement(client, org, total=4)
    _alloc(client, ag["id"], EVENT_ID, 3)
    r = _alloc(client, ag["id"], EVENT2_ID, 2)
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "allocation_exceeds_remaining"


def test_cancel_event_then_reclaim_requires_confirmation(client, org):
    ag = _agreement(client, org)
    alloc = _alloc(client, ag["id"], EVENT_ID, 3).json()
    r = client.post(f"/stubs/events/{EVENT_ID}/cancel")
    assert r.status_code == 200
    assert [a["id"] for a in r.json()["affected_allocations"]] == [alloc["id"]]
    # 无商务确认不可回收
    r = client.post(f"/allocations/{alloc['id']}/reclaim", json={})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "business_confirmation_required"
    r = client.post(f"/allocations/{alloc['id']}/reclaim",
                    json={"confirmed_by": "商务负责人"})
    assert r.status_code == 200 and r.json()["status"] == "reclaimed"
    detail = client.get(f"/annual-agreements/{ag['id']}").json()
    assert detail["allocated_quantity"] == 0 and detail["remaining_quantity"] == 10


def test_transfer_requires_confirmation_and_conserves(client, org):
    ag = _agreement(client, org)
    alloc = _alloc(client, ag["id"], EVENT_ID, 3).json()
    assert client.post(f"/allocations/{alloc['id']}/transfer",
                       json={"to_event_id": EVENT2_ID}).status_code == 422
    r = client.post(f"/allocations/{alloc['id']}/transfer",
                    json={"to_event_id": EVENT2_ID, "confirmed_by": "商务负责人"})
    assert r.status_code == 200
    detail = client.get(f"/annual-agreements/{ag['id']}").json()
    assert detail["allocated_quantity"] == 3 and detail["remaining_quantity"] == 7
    active = [a for a in detail["allocations"] if a["status"] == "active"]
    assert len(active) == 1 and active[0]["event_id"] == EVENT2_ID


def test_total_quantity_must_be_positive(client, org):
    for total in (0, -1):
        r = client.post("/annual-agreements",
                        json={"org_id": org["id"], "title": "年度协议（虚构）",
                              "total_quantity": total})
        assert r.status_code == 422
        assert r.json()["detail"]["code"] == "total_quantity_invalid"


def test_confirmed_by_spaces_rejected(client, org):
    ag = _agreement(client, org)
    alloc = _alloc(client, ag["id"], EVENT_ID, 3).json()
    r = client.post(f"/allocations/{alloc['id']}/reclaim",
                    json={"confirmed_by": "   "})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "business_confirmation_required"
    r = client.post(f"/allocations/{alloc['id']}/transfer",
                    json={"to_event_id": EVENT2_ID, "confirmed_by": "  "})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "business_confirmation_required"


def _concurrent(fn, n=2):
    """n 个线程同时执行 fn(client)，各自独立 TestClient/会话。"""
    import threading
    from fastapi.testclient import TestClient
    from app.main import app
    barrier = threading.Barrier(n)
    results, errors = [], []

    def worker():
        try:
            with TestClient(app) as c:
                barrier.wait(timeout=10)
                results.append(fn(c))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert not errors, errors
    return results


def test_concurrent_allocation_never_overallocates(client, org):
    """B1 回归：总量 1 时两笔并发分配只能成功一笔，剩余永不为负。"""
    ag = _agreement(client, org, total=1)
    results = _concurrent(
        lambda c: c.post(f"/annual-agreements/{ag['id']}/allocations",
                         json={"event_id": EVENT_ID, "quantity": 1}).status_code)
    assert sorted(results) == [201, 422]
    detail = client.get(f"/annual-agreements/{ag['id']}").json()
    assert detail["allocated_quantity"] == 1
    assert detail["remaining_quantity"] == 0


def test_concurrent_transfer_only_once(client, org):
    """B1 回归：同一笔分配并发转移只能成功一次，不重复计入。"""
    ag = _agreement(client, org, total=1)
    alloc = _alloc(client, ag["id"], EVENT_ID, 1).json()
    results = _concurrent(
        lambda c: c.post(f"/allocations/{alloc['id']}/transfer",
                         json={"to_event_id": EVENT2_ID,
                               "confirmed_by": "商务负责人"}).status_code)
    assert sorted(results) == [200, 422]
    detail = client.get(f"/annual-agreements/{ag['id']}").json()
    assert detail["allocated_quantity"] == 1
    assert detail["remaining_quantity"] == 0
    active = [a for a in detail["allocations"] if a["status"] == "active"]
    assert len(active) == 1 and active[0]["event_id"] == EVENT2_ID


def test_cancellation_pending_survives_restart(client, org):
    """取消事件与待商务确认状态落库：模拟服务重启后仍可查、仍可确认处理。"""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import engine

    ag = _agreement(client, org)
    alloc = _alloc(client, ag["id"], EVENT_ID, 3).json()
    r = client.post(f"/stubs/events/{EVENT_ID}/cancel")
    assert r.status_code == 200
    assert r.json()["cancellation_status"] == "待商务确认"
    assert r.json()["pending_allocations"][0]["pending_business_confirmation"] is True

    # 模拟重启：断开全部连接池、新建客户端（无任何进程内状态可依赖）
    engine.dispose()
    with TestClient(app) as restarted:
        events = restarted.get("/stubs/events").json()
        assert [e for e in events if e["id"] == EVENT_ID][0]["status"] == "已取消"
        pending = restarted.get("/event-cancellations",
                                params={"status": "待商务确认"}).json()
        assert len(pending) == 1
        assert pending[0]["event_id"] == EVENT_ID
        assert [a["id"] for a in pending[0]["pending_allocations"]] == [alloc["id"]]
        # 重启后仍须商务确认才能回收，回收后取消事件置已处理
        assert restarted.post(f"/allocations/{alloc['id']}/reclaim",
                              json={}).status_code == 422
        r = restarted.post(f"/allocations/{alloc['id']}/reclaim",
                           json={"confirmed_by": "商务负责人"})
        assert r.status_code == 200
        assert r.json()["pending_business_confirmation"] is False
        done = restarted.get("/event-cancellations",
                             params={"status": "已处理"}).json()
        assert len(done) == 1 and done[0]["pending_allocations"] == []
