"""B4 回归：EVT-10 导入——金额严格整数分、非法行带行号中文 422、整批原子。"""
from conftest import EVENT_ID


def _row(**kw):
    return {"event_id": EVENT_ID, "org_name": "导入机构（虚构）",
            "topic": "导入合作", "stage": "推进中",
            "amount_cents": 12345, "currency": "CNY", **kw}


def _import(client, items):
    return client.post("/import/cooperations", json={"items": items})


def test_import_valid_rows(client):
    r = _import(client, [_row(), _row(org_name="另一机构（虚构）",
                                      stage="已确认",
                                      evidence_link="https://example.com/e",
                                      next_step_date="2027-03-01")])
    assert r.status_code == 201, r.text
    assert r.json()["created_count"] == 2
    assert r.json()["items"][0]["amount_cents"] == 12345


def test_import_rejects_float_and_string_amount(client):
    for bad in (1.5, "abc", "12345"):
        r = _import(client, [_row(amount_cents=bad)])
        assert r.status_code == 422, (bad, r.text)
        detail = r.json()["detail"]
        assert detail["code"] == "import_row_invalid"
        assert detail["row"] == 1
        assert "第 1 行" in detail["message"]


def test_import_missing_event_or_org_is_422_not_500(client):
    r = _import(client, [_row(event_id=None)])
    assert r.status_code == 422
    assert r.json()["detail"]["row"] == 1
    r = _import(client, [_row(org_name=None)])
    assert r.status_code == 422
    assert r.json()["detail"]["row"] == 1


def test_import_unknown_event_or_org_is_422(client):
    r = _import(client, [_row(event_id="99999999-9999-4999-8999-999999999999")])
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "event_not_found"
    r = _import(client, [_row(org_name=None,
                              org_id="99999999-9999-4999-8999-999999999999")])
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "org_not_found"


def test_import_bad_date_and_spaces_evidence(client):
    r = _import(client, [_row(next_step_date="不是日期")])
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "import_row_invalid"
    r = _import(client, [_row(stage="已确认", evidence_link="   ")])
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "evidence_link_required"
    assert r.json()["detail"]["row"] == 1


def test_import_batch_is_atomic(client):
    r = _import(client, [_row(), _row(amount_cents=1.5)])
    assert r.status_code == 422
    assert r.json()["detail"]["row"] == 2
    # 第一行也不落库
    assert client.get("/cooperations").json() == []
    assert client.get("/orgs").json() == []
