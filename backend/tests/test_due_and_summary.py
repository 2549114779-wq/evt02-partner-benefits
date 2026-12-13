"""验收标准 (5)：待收/待交筛选与汇总、到期跟进——汇总含阶段计数、
待收待交计数、逾期；due-followups 分 overdue 与 7 天内 upcoming。"""
from datetime import date, timedelta
from conftest import EVENT_ID, make_coop, make_confirmed_coop, make_benefit

TODAY = date.today()


def _setup(client, org):
    coop = make_confirmed_coop(
        client, org["id"],
        next_step_date=(TODAY + timedelta(days=3)).isoformat())
    make_benefit(client, coop["id"], direction="receivable",
                 due_date=(TODAY - timedelta(days=2)).isoformat())   # 逾期
    make_benefit(client, coop["id"], direction="payable",
                 due_date=(TODAY + timedelta(days=5)).isoformat())   # 7 天内
    make_benefit(client, coop["id"], direction="payable",
                 due_date=(TODAY + timedelta(days=30)).isoformat())  # 远期
    make_coop(client, org["id"], stage="推进中",
              next_step_date=(TODAY - timedelta(days=1)).isoformat())
    return coop


def test_summary_counts(client, org):
    _setup(client, org)
    s = client.get(f"/events/{EVENT_ID}/cooperation-summary").json()
    assert s["cooperation_progress"] == {"已确认": 1, "推进中": 1}
    assert s["receivable"]["count"] == 1
    assert s["payable"]["count"] == 2
    assert s["pending_benefit_count"] == 3
    assert s["overdue_count"] == 1 and len(s["overdue_items"]) == 1


def test_direction_filter(client, org):
    _setup(client, org)
    rec = client.get("/benefits", params={"event_id": EVENT_ID,
                                          "direction": "receivable"}).json()
    pay = client.get("/benefits", params={"event_id": EVENT_ID,
                                          "direction": "payable"}).json()
    assert len(rec) == 1 and len(pay) == 2


def test_due_followups_overdue_and_upcoming(client, org):
    _setup(client, org)
    r = client.get(f"/events/{EVENT_ID}/due-followups",
                   params={"within_days": 7}).json()
    overdue_types = sorted(i["type"] for i in r["overdue"])
    assert overdue_types == ["benefit", "cooperation"]
    upcoming_dates = [i["date"] for i in r["upcoming"]]
    assert (TODAY + timedelta(days=3)).isoformat() in upcoming_dates
    assert (TODAY + timedelta(days=5)).isoformat() in upcoming_dates
    assert (TODAY + timedelta(days=30)).isoformat() not in upcoming_dates
