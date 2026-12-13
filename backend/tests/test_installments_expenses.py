"""验收标准 (7)：分期与费用台账——金额以「分」存储并带币种，
凭证可回查；费用按币种汇总预算/实际。"""
from conftest import EVENT_ID


def test_installments_amount_cents_currency_voucher(client, org):
    ag = client.post("/annual-agreements",
                     json={"org_id": org["id"], "title": "年度协议（虚构）",
                           "total_quantity": 10, "amount_cents": 90000000,
                           "currency": "CNY"}).json()
    for seq in (1, 2, 3):
        r = client.post(f"/annual-agreements/{ag['id']}/installments",
                        json={"seq": seq, "agreed_amount_cents": 30000000,
                              "received_amount_cents": 30000000 if seq == 1 else 0,
                              "currency": "CNY", "agreed_date": f"2027-0{seq*3}-01",
                              "received_date": "2027-03-02" if seq == 1 else None,
                              "voucher_url": "https://example.com/v/pay1" if seq == 1 else None})
        assert r.status_code == 201
    rows = client.get(f"/annual-agreements/{ag['id']}/installments").json()
    assert len(rows) == 3
    assert rows[0]["agreed_amount_cents"] == 30000000
    assert rows[0]["currency"] == "CNY"
    assert rows[0]["voucher_url"] == "https://example.com/v/pay1"  # 凭证回查


def test_expenses_and_summary_by_currency(client, org):
    for category, budget, actual, cur in [
            ("场地", 100000, 90000, "CNY"), ("搭建", 200000, 210000, "CNY"),
            ("嘉宾差旅", 50000, 48000, "USD")]:
        r = client.post("/expenses",
                        json={"event_id": EVENT_ID, "category": category,
                              "budget_amount_cents": budget,
                              "actual_amount_cents": actual, "currency": cur,
                              "voucher_url": f"https://example.com/v/{category}"})
        assert r.status_code == 201
    rows = client.get("/expenses", params={"event_id": EVENT_ID}).json()
    assert len(rows) == 3 and rows[0]["voucher_url"].startswith("https://")
    summary = client.get(f"/events/{EVENT_ID}/expense-summary").json()
    by_cur = {i["currency"]: i for i in summary["by_currency"]}
    assert by_cur["CNY"]["budget_amount_cents"] == 300000
    assert by_cur["CNY"]["actual_amount_cents"] == 300000
    assert by_cur["USD"]["actual_amount_cents"] == 48000
