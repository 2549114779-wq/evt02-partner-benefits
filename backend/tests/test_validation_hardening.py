"""B3 回归：空格不能充当依据链接/凭证；链接类字段须为 http/https URL。"""
from conftest import EVENT_ID, make_coop, make_confirmed_coop, make_benefit


def test_spaces_evidence_link_rejected_on_create(client, org):
    r = client.post("/cooperations", json={
        "event_id": EVENT_ID, "org_id": org["id"], "stage": "已确认",
        "evidence_link": "   "})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "evidence_link_required"


def test_spaces_evidence_link_rejected_on_stage_change(client, org):
    coop = make_coop(client, org["id"])
    r = client.patch(f"/cooperations/{coop['id']}/stage",
                     json={"stage": "已确认", "evidence_link": "   "})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "evidence_link_required"
    assert client.get(f"/cooperations/{coop['id']}").json()["stage"] != "已确认"


def test_invalid_evidence_link_format_rejected(client, org):
    coop = make_coop(client, org["id"])
    r = client.patch(f"/cooperations/{coop['id']}/stage",
                     json={"stage": "已确认", "evidence_link": "不是链接"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "evidence_link_invalid"


def test_evidence_link_is_stripped(client, org):
    coop = make_coop(client, org["id"])
    r = client.patch(f"/cooperations/{coop['id']}/stage",
                     json={"stage": "已确认",
                           "evidence_link": "  https://example.com/e  "})
    assert r.status_code == 200
    assert r.json()["evidence_link"] == "https://example.com/e"


def test_spaces_voucher_url_rejected(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=1)
    r = client.post(f"/benefits/{b['id']}/deliveries",
                    json={"quantity": 1, "voucher_type": "link",
                          "voucher_url": "   "})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "voucher_required"


def test_invalid_voucher_url_format_rejected(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"], quantity=1)
    r = client.post(f"/benefits/{b['id']}/deliveries",
                    json={"quantity": 1, "voucher_type": "image",
                          "voucher_url": "ftp://example.com/x.png"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "voucher_url_invalid"
