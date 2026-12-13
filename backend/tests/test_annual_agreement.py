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
