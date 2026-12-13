from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from ..database import get_db
from .. import models, schemas
from ..stubs import amount_authorized
from ..serializers import (err, not_found, agreement_out, allocation_out, allocations_of,
                           installment_out, write_audit)

router = APIRouter(tags=["agreements"])


def _get_agreement(db, agreement_id):
    ag = db.get(models.AnnualAgreement, agreement_id)
    if not ag or ag.deleted_at:
        raise not_found("年度协议")
    return ag


@router.get("/annual-agreements")
def list_agreements(request: Request, db=Depends(get_db)):
    auth = amount_authorized(request)
    rows = db.scalars(select(models.AnnualAgreement).where(
        models.AnnualAgreement.deleted_at.is_(None))
        .order_by(models.AnnualAgreement.created_at)).all()
    return [agreement_out(db, a, auth) for a in rows]


@router.post("/annual-agreements", status_code=201)
def create_agreement(body: schemas.AgreementIn, request: Request, db=Depends(get_db)):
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
    ag = _get_agreement(db, agreement_id)
    allocated = sum(a.quantity for a in allocations_of(db, ag.id) if a.status == "active")
    remaining = ag.total_quantity - allocated
    if body.quantity <= 0:
        raise err("quantity_required", "分配数量必须大于 0")
    if body.quantity > remaining:
        raise err("allocation_exceeds_remaining",
                  f"分配数量 {body.quantity} 超过剩余 {remaining}")
    a = models.AgreementAllocation(agreement_id=agreement_id, status="active",
                                   **body.model_dump())
    db.add(a); db.commit(); db.refresh(a)
    return allocation_out(a)


@router.post("/allocations/{allocation_id}/reclaim")
def reclaim(allocation_id: str, body: schemas.ReclaimIn, db=Depends(get_db)):
    a = db.get(models.AgreementAllocation, allocation_id)
    if not a or a.deleted_at:
        raise not_found("分配")
    if not body.confirmed_by:
        raise err("business_confirmation_required", "回收分配必须经商务确认（confirmed_by 必填）")
    if a.status != "active":
        raise err("allocation_not_active", "只有 active 分配可回收")
    a.status = "reclaimed"
    write_audit(db, "allocation", a.id, "reclaim", body.confirmed_by, f"event={a.event_id}")
    db.commit(); db.refresh(a)
    return allocation_out(a)


@router.post("/allocations/{allocation_id}/transfer")
def transfer(allocation_id: str, body: schemas.TransferIn, db=Depends(get_db)):
    a = db.get(models.AgreementAllocation, allocation_id)
    if not a or a.deleted_at:
        raise not_found("分配")
    if not body.confirmed_by:
        raise err("business_confirmation_required", "转移分配必须经商务确认（confirmed_by 必填）")
    if not body.to_event_id:
        raise err("to_event_required", "转移必须指定目标活动 to_event_id")
    if a.status != "active":
        raise err("allocation_not_active", "只有 active 分配可转移")
    a.status = "transferred"
    new = models.AgreementAllocation(agreement_id=a.agreement_id, event_id=body.to_event_id,
                                     quantity=a.quantity, status="active",
                                     note=f"由分配 {a.id} 转移")
    db.add(new)
    write_audit(db, "allocation", a.id, "transfer", body.confirmed_by,
                f"{a.event_id} -> {body.to_event_id}")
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
