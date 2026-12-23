from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from ..database import get_db
from .. import models, schemas
from ..stubs import amount_authorized
from ..serializers import (err, not_found, agreement_out, allocation_out, allocations_of,
                           installment_out, write_audit, lock_row, clean, confirmed_by)

router = APIRouter(tags=["agreements"])


def _get_agreement(db, agreement_id):
    ag = db.get(models.AnnualAgreement, agreement_id)
    if not ag or ag.deleted_at:
        raise not_found("年度协议")
    return ag



def _resolve_pending(db, allocation):
    """商务确认回收/转移后清待确认标记；该取消事件无待确认分配时置已处理。"""
    cid = allocation.cancellation_id
    allocation.pending_business_confirmation = False
    if cid:
        still = [a for a in db.scalars(select(models.AgreementAllocation).where(
            models.AgreementAllocation.cancellation_id == cid,
            models.AgreementAllocation.pending_business_confirmation.is_(True),
            models.AgreementAllocation.deleted_at.is_(None))).all()
            if a.id != allocation.id]
        if not still:
            c = db.get(models.EventCancellation, cid)
            if c and c.status == "待商务确认":
                c.status = "已处理"
                c.resolved_at = datetime.now(timezone.utc)

@router.get("/annual-agreements")
def list_agreements(request: Request, db=Depends(get_db)):
    auth = amount_authorized(request)
    rows = db.scalars(select(models.AnnualAgreement).where(
        models.AnnualAgreement.deleted_at.is_(None))
        .order_by(models.AnnualAgreement.created_at)).all()
    return [agreement_out(db, a, auth) for a in rows]


@router.post("/annual-agreements", status_code=201)
def create_agreement(body: schemas.AgreementIn, request: Request, db=Depends(get_db)):
    if body.total_quantity <= 0:
        raise err("total_quantity_invalid", "协议总量必须为正整数")
    ag = models.AnnualAgreement(**body.model_dump())
    db.add(ag); db.commit(); db.refresh(ag)
    return agreement_out(db, ag, amount_authorized(request))


@router.get("/annual-agreements/{agreement_id}")
def get_agreement(agreement_id: str, request: Request, db=Depends(get_db)):
    ag = _get_agreement(db, agreement_id)
    auth = amount_authorized(request)
    out = agreement_out(db, ag, auth)
    out["allocations"] = [allocation_out(a) for a in allocations_of(db, ag.id)]
    insts = db.scalars(select(models.Installment).where(
        models.Installment.agreement_id == ag.id,
        models.Installment.deleted_at.is_(None)).order_by(models.Installment.seq)).all()
    out["installments"] = [installment_out(i, auth) for i in insts]
    return out


@router.post("/annual-agreements/{agreement_id}/allocations", status_code=201)
def create_allocation(agreement_id: str, body: schemas.AllocationIn, db=Depends(get_db)):
    if body.quantity <= 0:
        raise err("quantity_required", "分配数量必须大于 0")
    # 先锁协议行再重算剩余，并发分配串行化，剩余永不为负
    ag = lock_row(db, models.AnnualAgreement, agreement_id, "年度协议")
    allocated = sum(a.quantity for a in allocations_of(db, ag.id) if a.status == "active")
    remaining = ag.total_quantity - allocated
    if body.quantity > remaining:
        raise err("allocation_exceeds_remaining",
                  f"分配数量 {body.quantity} 超过剩余 {remaining}")
    a = models.AgreementAllocation(agreement_id=agreement_id, status="active",
                                   **body.model_dump())
    db.add(a); db.commit(); db.refresh(a)
    return allocation_out(a)


@router.post("/allocations/{allocation_id}/reclaim")
def reclaim(allocation_id: str, body: schemas.ReclaimIn, db=Depends(get_db)):
    # 锁分配记录后重查状态，并发回收/转移只有一个能成功
    a = lock_row(db, models.AgreementAllocation, allocation_id, "分配")
    confirmer = confirmed_by(body.confirmed_by)
    if a.status != "active":
        raise err("allocation_not_active", "只有 active 分配可回收")
    a.status = "reclaimed"
    _resolve_pending(db, a)
    write_audit(db, "allocation", a.id, "reclaim", confirmer, f"event={a.event_id}")
    db.commit(); db.refresh(a)
    return allocation_out(a)


@router.post("/allocations/{allocation_id}/transfer")
def transfer(allocation_id: str, body: schemas.TransferIn, db=Depends(get_db)):
    a = lock_row(db, models.AgreementAllocation, allocation_id, "分配")
    confirmer = confirmed_by(body.confirmed_by)
    to_event_id = clean(body.to_event_id)
    if not to_event_id:
        raise err("to_event_required", "转移必须指定目标活动 to_event_id")
    if a.status != "active":
        raise err("allocation_not_active", "只有 active 分配可转移")
    a.status = "transferred"
    _resolve_pending(db, a)
    new = models.AgreementAllocation(agreement_id=a.agreement_id, event_id=to_event_id,
                                     quantity=a.quantity, status="active",
                                     note=f"由分配 {a.id} 转移")
    db.add(new)
    write_audit(db, "allocation", a.id, "transfer", confirmer,
                f"{a.event_id} -> {to_event_id}")
    db.commit(); db.refresh(a); db.refresh(new)
    return {"from_allocation": allocation_out(a), "to_allocation": allocation_out(new),
            **allocation_out(new)}


@router.post("/annual-agreements/{agreement_id}/installments", status_code=201)
def create_installment(agreement_id: str, body: schemas.InstallmentIn,
                       request: Request, db=Depends(get_db)):
    _get_agreement(db, agreement_id)
    i = models.Installment(agreement_id=agreement_id, **body.model_dump())
    db.add(i); db.commit(); db.refresh(i)
    return installment_out(i, amount_authorized(request))


@router.get("/annual-agreements/{agreement_id}/installments")
def list_installments(agreement_id: str, request: Request, db=Depends(get_db)):
    _get_agreement(db, agreement_id)
    auth = amount_authorized(request)
    rows = db.scalars(select(models.Installment).where(
        models.Installment.agreement_id == agreement_id,
        models.Installment.deleted_at.is_(None)).order_by(models.Installment.seq)).all()
    return [installment_out(i, auth) for i in rows]
