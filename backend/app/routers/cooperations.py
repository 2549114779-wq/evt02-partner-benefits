from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from ..database import get_db
from .. import models, schemas
from ..stubs import amount_authorized
from ..serializers import (err, not_found, org_out, coop_out, item_out, benefit_out,
                           write_audit, clean, evidence_link)

router = APIRouter(tags=["orgs-cooperations"])


def _org_name(db, org_id):
    o = db.get(models.Org, org_id)
    return o.name if o else None


@router.get("/orgs")
def list_orgs(q: str | None = None, db=Depends(get_db)):
    stmt = select(models.Org).where(models.Org.deleted_at.is_(None))
    if q:
        stmt = stmt.where(models.Org.name.contains(q))
    return [org_out(o) for o in db.scalars(stmt.order_by(models.Org.created_at)).all()]


@router.post("/orgs", status_code=201)
def create_org(body: schemas.OrgIn, db=Depends(get_db)):
    dup = db.scalar(select(models.Org).where(models.Org.name == body.name,
                                             models.Org.deleted_at.is_(None)))
    if dup:
        raise err("org_duplicate", f"机构「{body.name}」已存在，请搜索复用")
    o = models.Org(**body.model_dump())
    db.add(o); db.commit(); db.refresh(o)
    return org_out(o)


@router.get("/orgs/{org_id}")
def get_org(org_id: str, db=Depends(get_db)):
    o = db.get(models.Org, org_id)
    if not o or o.deleted_at:
        raise not_found("机构")
    return org_out(o)


@router.get("/cooperations")
def list_cooperations(request: Request, event_id: str | None = None,
                      stage: str | None = None, org_id: str | None = None,
                      db=Depends(get_db)):
    stmt = select(models.Cooperation).where(models.Cooperation.deleted_at.is_(None))
    if event_id:
        stmt = stmt.where(models.Cooperation.event_id == event_id)
    if stage:
        stmt = stmt.where(models.Cooperation.stage == stage)
    if org_id:
        stmt = stmt.where(models.Cooperation.org_id == org_id)
    auth = amount_authorized(request)
    return [coop_out(c, auth, _org_name(db, c.org_id))
            for c in db.scalars(stmt.order_by(models.Cooperation.created_at)).all()]


@router.post("/cooperations", status_code=201)
def create_cooperation(body: schemas.CooperationIn, request: Request, db=Depends(get_db)):
    body.stage = clean(body.stage) or "推进中"
    body.evidence_link = evidence_link(body.evidence_link,
                                       required=(body.stage == "已确认"))
    c = models.Cooperation(**body.model_dump())
    db.add(c); db.commit(); db.refresh(c)
    return coop_out(c, amount_authorized(request), _org_name(db, c.org_id))


@router.get("/cooperations/{coop_id}")
def get_cooperation(coop_id: str, request: Request, db=Depends(get_db)):
    c = db.get(models.Cooperation, coop_id)
    if not c or c.deleted_at:
        raise not_found("合作")
    items = db.scalars(select(models.CooperationItem).where(
        models.CooperationItem.cooperation_id == coop_id,
        models.CooperationItem.deleted_at.is_(None))).all()
    benefits = db.scalars(select(models.Benefit).where(
        models.Benefit.cooperation_id == coop_id,
        models.Benefit.deleted_at.is_(None))).all()
    out = coop_out(c, amount_authorized(request), _org_name(db, c.org_id))
    out["items"] = [item_out(i) for i in items]
    out["benefits"] = [benefit_out(db, b) for b in benefits]
    return out


@router.post("/cooperations/{coop_id}/items", status_code=201)
def create_item(coop_id: str, body: schemas.CooperationItemIn, db=Depends(get_db)):
    c = db.get(models.Cooperation, coop_id)
    if not c or c.deleted_at:
        raise not_found("合作")
    i = models.CooperationItem(cooperation_id=coop_id, **body.model_dump())
    db.add(i); db.commit(); db.refresh(i)
    return item_out(i)


@router.patch("/cooperations/{coop_id}/stage")
def change_stage(coop_id: str, body: schemas.StageIn, request: Request, db=Depends(get_db)):
    c = db.get(models.Cooperation, coop_id)
    if not c or c.deleted_at:
        raise not_found("合作")
    if c.stage == "已终止":
        raise err("cooperation_terminated", "已终止的合作不可再变更阶段")
    stage = clean(body.stage)
    if not stage:
        raise err("stage_required", "阶段不能为空")
    provided = evidence_link(body.evidence_link, required=False)
    if stage == "已确认":
        # 请求未带时沿用已有依据，但已有依据同样须通过非空/格式校验
        provided = evidence_link(provided or c.evidence_link, required=True)
    old = c.stage
    c.stage = stage
    if provided:
        c.evidence_link = provided
    # 阶段变更只写日志，绝不自动生成 benefit
    write_audit(db, "cooperation", c.id, "stage_change", body.actor, f"{old} -> {stage}")
    db.commit(); db.refresh(c)
    return coop_out(c, amount_authorized(request), _org_name(db, c.org_id))
