"""验收标准 (1)：合作阶段流转——改已确认无依据链接返回 422；
阶段变更不自动生成 benefit；已终止不可再改；机构同名查重。"""
from conftest import make_coop


def test_confirm_without_evidence_422(client, org):
    coop = make_coop(client, org["id"])
    r = client.patch(f"/cooperations/{coop['id']}/stage", json={"stage": "已确认"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "evidence_link_required"


def test_confirm_with_evidence_and_no_benefit_generated(client, org):
    coop = make_coop(client, org["id"])
    r = client.patch(f"/cooperations/{coop['id']}/stage",
                     json={"stage": "已确认", "evidence_link": "https://example.com/e"})
    assert r.status_code == 200 and r.json()["stage"] == "已确认"
    detail = client.get(f"/cooperations/{coop['id']}").json()
    assert detail["benefits"] == []  # 阶段变更不生成 benefit
    assert client.get("/benefits").json() == []


def test_terminated_cannot_change(client, org):
    coop = make_coop(client, org["id"])
    client.patch(f"/cooperations/{coop['id']}/stage", json={"stage": "已终止"})
    r = client.patch(f"/cooperations/{coop['id']}/stage", json={"stage": "推进中"})
    assert r.status_code == 422


def test_org_duplicate_422_and_search(client, org):
    r = client.post("/orgs", json={"name": "测试机构（虚构）"})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "org_duplicate"
    found = client.get("/orgs", params={"q": "测试机构"}).json()
    assert len(found) == 1 and found[0]["id"] == org["id"]


def test_stage_change_writes_audit(client, org):
    coop = make_coop(client, org["id"])
    client.patch(f"/cooperations/{coop['id']}/stage", json={"stage": "已沟通"})
    logs = client.get("/audit-logs", params={"entity": "cooperation",
                                             "entity_id": coop["id"]}).json()
    assert any(log["action"] == "stage_change" for log in logs)
