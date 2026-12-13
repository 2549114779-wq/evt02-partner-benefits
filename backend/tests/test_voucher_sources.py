"""验收标准 (4)：凭证来源校验——未审核素材版本作凭证 422
（asset_not_approved）；已审核版本/发布回执/链接凭证可交付。"""
from conftest import make_confirmed_coop, make_benefit


def _benefit(client, org):
    coop = make_confirmed_coop(client, org["id"])
    return make_benefit(client, coop["id"], quantity=5)


def test_unapproved_asset_version_422(client, org):
    b = _benefit(client, org)
    r = client.post(f"/benefits/{b['id']}/deliveries",
                    json={"quantity": 1, "voucher_type": "asset_version",
                          "voucher_ref": "asset-v3-draft", "submitted_by": "提交人"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "asset_not_approved"


def test_approved_asset_version_ok(client, org):
    b = _benefit(client, org)
    r = client.post(f"/benefits/{b['id']}/deliveries",
                    json={"quantity": 1, "voucher_type": "asset_version",
                          "voucher_ref": "asset-v2", "submitted_by": "提交人"})
    assert r.status_code == 201


def test_publish_receipt_ok_and_unknown_422(client, org):
    b = _benefit(client, org)
    ok = client.post(f"/benefits/{b['id']}/deliveries",
                     json={"quantity": 1, "voucher_type": "publish_receipt",
                           "voucher_ref": "receipt-001"})
    assert ok.status_code == 201
    bad = client.post(f"/benefits/{b['id']}/deliveries",
                      json={"quantity": 1, "voucher_type": "publish_receipt",
                            "voucher_ref": "receipt-999"})
    assert bad.status_code == 422


def test_stub_lists(client):
    assets = client.get("/stubs/asset-versions").json()
    assert any(a["approved"] is False for a in assets)
    assert client.get("/stubs/publish-receipts").status_code == 200
    events = client.get("/stubs/events").json()
    assert len(events) == 3 and all("timezone" in e for e in events)
