"""验收标准 (3)：分次交付与验收——1/2 显示「1／2，部分交付」；
退回必填差异且原凭证保留；全部验收后 fulfilled；取消必填原因。"""
from conftest import make_confirmed_coop, make_benefit


def _deliver(client, benefit_id, qty=1, url="https://example.com/v/1"):
    r = client.post(f"/benefits/{benefit_id}/deliveries",
                    json={"quantity": qty, "voucher_type": "link",
                          "voucher_url": url, "submitted_by": "提交人"})
    assert r.status_code == 201, r.text
    return r.json()


def test_partial_delivery_display_text(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=2)
    _deliver(client, b["id"], qty=1)
    detail = client.get(f"/benefits/{b['id']}").json()
    assert detail["status"] == "部分交付"
    assert detail["display_text"] == "1／2，部分交付"
    assert detail["delivered_quantity"] == 1 and detail["fulfilled"] is False


def test_full_delivery_then_accept_fulfilled(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=2)
    d1 = _deliver(client, b["id"], qty=1)
    d2 = _deliver(client, b["id"], qty=1, url="https://example.com/v/2")
    assert client.get(f"/benefits/{b['id']}").json()["status"] == "待验收"
    client.post(f"/deliveries/{d1['id']}/accept", json={"reviewer": "验收人"})
    r = client.post(f"/deliveries/{d2['id']}/accept", json={"reviewer": "验收人"})
    assert r.json()["benefit"]["status"] == "已验收"
    assert r.json()["benefit"]["fulfilled"] is True


def test_reject_requires_diff_and_keeps_voucher(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=1)
    d = _deliver(client, b["id"], qty=1)
    r = client.post(f"/deliveries/{d['id']}/reject", json={"reviewer": "验收人"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "review_diff_required"
    r = client.post(f"/deliveries/{d['id']}/reject",
                    json={"reviewer": "验收人", "diff": "Logo 尺寸不符"})
    assert r.status_code == 200
    detail = client.get(f"/benefits/{b['id']}").json()
    assert detail["status"] == "待交付"  # 状态回退重算
    kept = detail["deliveries"][0]
    assert kept["voucher_url"] == "https://example.com/v/1"  # 原凭证保留可查
    assert kept["review_status"] == "已退回" and kept["review_diff"] == "Logo 尺寸不符"


def test_cancel_requires_reason(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"])
    assert client.post(f"/benefits/{b['id']}/cancel", json={}).status_code == 422
    r = client.post(f"/benefits/{b['id']}/cancel", json={"reason": "对方取消"})
    assert r.json()["status"] == "已取消"
    # 已取消不可交付
    r = client.post(f"/benefits/{b['id']}/deliveries",
                    json={"quantity": 1, "voucher_type": "link",
                          "voucher_url": "https://example.com/v"})
    assert r.status_code == 422


def _deliver_raw(client, benefit_id, qty, url="https://example.com/v/x"):
    return client.post(f"/benefits/{benefit_id}/deliveries",
                       json={"quantity": qty, "voucher_type": "link",
                             "voucher_url": url, "submitted_by": "提交人"})


def test_delivery_quantity_must_be_positive(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=2)
    for qty in (0, -1):
        r = _deliver_raw(client, b["id"], qty)
        assert r.status_code == 422
        assert r.json()["detail"]["code"] == "delivery_quantity_invalid"


def test_delivery_cannot_exceed_remaining(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=2)
    _deliver(client, b["id"], qty=1)
    r = _deliver_raw(client, b["id"], 2)  # 剩余可交付只有 1
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "delivery_exceeds_remaining"
    detail = client.get(f"/benefits/{b['id']}").json()
    assert detail["delivered_quantity"] == 1


def test_pending_delivery_blocks_fulfilled(client, org):
    """B2 回归：仍有待验收交付时不得兑现，全部验收后才兑现。"""
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=2)
    d1 = _deliver(client, b["id"], qty=1)
    d2 = _deliver(client, b["id"], qty=1, url="https://example.com/v/2")
    r = client.post(f"/deliveries/{d2['id']}/accept", json={"reviewer": "验收人"})
    assert r.status_code == 200
    assert r.json()["benefit"]["fulfilled"] is False
    assert r.json()["benefit"]["status"] == "待验收"
    r = client.post(f"/deliveries/{d1['id']}/accept", json={"reviewer": "验收人"})
    assert r.json()["benefit"]["fulfilled"] is True
    assert r.json()["benefit"]["status"] == "已验收"


def test_accept_reject_only_pending(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=2)
    d1 = _deliver(client, b["id"], qty=1)
    d2 = _deliver(client, b["id"], qty=1, url="https://example.com/v/2")
    client.post(f"/deliveries/{d1['id']}/accept", json={"reviewer": "验收人"})
    # 已验收不可退回
    r = client.post(f"/deliveries/{d1['id']}/reject",
                    json={"reviewer": "验收人", "diff": "想改"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "delivery_not_pending"
    client.post(f"/deliveries/{d2['id']}/reject",
                json={"reviewer": "验收人", "diff": "尺寸不符"})
    # 已退回不可直接验收
    r = client.post(f"/deliveries/{d2['id']}/accept", json={"reviewer": "验收人"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "delivery_not_pending"


def test_cancelled_benefit_delivery_cannot_be_accepted(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=1)
    d = _deliver(client, b["id"], qty=1)
    client.post(f"/benefits/{b['id']}/cancel", json={"reason": "对方取消"})
    r = client.post(f"/deliveries/{d['id']}/accept", json={"reviewer": "验收人"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "benefit_closed"
