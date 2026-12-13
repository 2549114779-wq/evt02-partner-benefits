"""验收标准 (8)：金额授权检查点——无授权（X-Amount-Authorized: false）
时合作/协议/分期/台账金额字段为 null，非金额字段正常；有授权时可见。"""
from conftest import EVENT_ID, make_confirmed_coop

NO_AUTH = {"X-Amount-Authorized": "false"}
AUTH = {"X-Amount-Authorized": "true"}


def _seed_amounts(client, org):
    coop = make_confirmed_coop(client, org["id"], amount_cents=500000, currency="CNY")
    ag = client.post("/annual-agreements",
                     json={"org_id": org["id"], "title": "年度协议（虚构）",
                           "total_quantity": 10, "amount_cents": 90000000,
                           "currency": "CNY"}).json()
    client.post(f"/annual-agreements/{ag['id']}/installments",
                json={"seq": 1, "agreed_amount_cents": 30000000,
                      "received_amount_cents": 10000000, "currency": "CNY"})
    client.post("/expenses",
                json={"event_id": EVENT_ID, "category": "场地",
                      "budget_amount_cents": 100000, "actual_amount_cents": 90000,
                      "currency": "CNY"})
    return coop, ag


def test_amounts_null_without_authorization(client, org):
    coop, ag = _seed_amounts(client, org)
    c = client.get(f"/cooperations/{coop['id']}", headers=NO_AUTH).json()
    assert c["amount_cents"] is None and c["topic"]  # 非金额字段正常
    detail = client.get(f"/annual-agreements/{ag['id']}", headers=NO_AUTH).json()
    assert detail["amount_cents"] is None
    assert detail["installments"][0]["agreed_amount_cents"] is None
    assert detail["installments"][0]["received_amount_cents"] is None
    expenses = client.get("/expenses", params={"event_id": EVENT_ID},
                          headers=NO_AUTH).json()
    assert expenses[0]["budget_amount_cents"] is None
    assert expenses[0]["actual_amount_cents"] is None
    assert expenses[0]["category"] == "场地"
    summary = client.get(f"/events/{EVENT_ID}/expense-summary",
                         headers=NO_AUTH).json()
    assert summary["by_currency"][0]["budget_amount_cents"] is None


def test_amounts_visible_with_authorization(client, org):
    coop, ag = _seed_amounts(client, org)
    c = client.get(f"/cooperations/{coop['id']}", headers=AUTH).json()
    assert c["amount_cents"] == 500000
    detail = client.get(f"/annual-agreements/{ag['id']}", headers=AUTH).json()
    assert detail["amount_cents"] == 90000000
    assert detail["installments"][0]["agreed_amount_cents"] == 30000000
