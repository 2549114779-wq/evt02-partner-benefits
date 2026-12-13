import os
import sys
import tempfile

# 测试库隔离（必须在导入 app 前指定）：fixture 会 drop_all 重建全部业务表，
# 因此绝不继承运行环境的 DATABASE_URL，避免误删业务数据。
# 默认用独立临时 SQLite；要在 PostgreSQL 上跑测试，显式设置专用测试库
# TEST_DATABASE_URL（切勿指向业务库）。
_test_url = os.environ.get("TEST_DATABASE_URL")
if _test_url:
    os.environ["DATABASE_URL"] = _test_url
else:
    _tmp = tempfile.mkdtemp(prefix="evt02-test-")
    os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.database import Base, engine, SessionLocal  # noqa: E402
from app import models, stubs  # noqa: E402

EVENT_ID = stubs.EVENTS[0]["id"]
EVENT2_ID = stubs.EVENTS[1]["id"]


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    stubs.CANCELLED_EVENT_IDS.clear()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def org(client):
    r = client.post("/orgs", json={"name": "测试机构（虚构）", "contact_name": "联系人"})
    assert r.status_code == 201
    return r.json()


def make_coop(client, org_id, stage="推进中", evidence=None, event_id=EVENT_ID, **kw):
    body = {"event_id": event_id, "org_id": org_id, "owner": "对接人",
            "topic": "测试合作", "stage": stage, "evidence_link": evidence, **kw}
    r = client.post("/cooperations", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def make_confirmed_coop(client, org_id, **kw):
    return make_coop(client, org_id, stage="已确认",
                     evidence="https://example.com/evidence", **kw)


def make_benefit(client, coop_id, **kw):
    body = {"direction": "receivable", "benefit_type": "嘉宾席位",
            "provider": "对方", "receiver": "我方", "quantity": 2, "unit": "席",
            "due_date": "2027-03-01", "executor": "执行人", **kw}
    r = client.post(f"/cooperations/{coop_id}/benefits", json=body)
    assert r.status_code == 201, r.text
    return r.json()
