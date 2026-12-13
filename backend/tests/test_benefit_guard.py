"""验收标准 (2)：权益生成守卫——合作未确认生成权益 422；
缺方向/数量/期限分别 422 且带明确 code。"""
from conftest import make_coop, make_confirmed_coop, make_benefit

FULL = {"direction": "receivable", "benefit_type": "嘉宾席位", "quantity": 2,
        "unit": "席", "due_date": "2027-03-01", "executor": "执行人"}


def test_unconfirmed_cooperation_422(client, org):
    coop = make_coop(client, org["id"], stage="已沟通")
    r = client.post(f"/cooperations/{coop['id']}/benefits", json=FULL)
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "cooperation_not_confirmed"


def test_missing_direction_422(client, org):
    coop = make_confirmed_coop(client, org["id"])
    body = {k: v for k, v in FULL.items() if k != "direction"}
    r = client.post(f"/cooperations/{coop['id']}/benefits", json=body)
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "direction_required"


def test_missing_quantity_422(client, org):
    coop = make_confirmed_coop(client, org["id"])
    body = {k: v for k, v in FULL.items() if k != "quantity"}
    r = client.post(f"/cooperations/{coop['id']}/benefits", json=body)
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "quantity_required"


def test_missing_due_date_422(client, org):
    coop = make_confirmed_coop(client, org["id"])
    body = {k: v for k, v in FULL.items() if k != "due_date"}
    r = client.post(f"/cooperations/{coop['id']}/benefits", json=body)
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "due_date_required"


def test_confirmed_complete_creates_benefit(client, org):
    coop = make_confirmed_coop(client, org["id"])
    b = make_benefit(client, coop["id"])
    assert b["status"] == "待交付" and b["display_text"] == "0／2，待交付"
