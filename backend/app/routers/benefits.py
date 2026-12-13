from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from ..database import get_db
from .. import models, schemas, stubs
from ..serializers import (err, not_found, benefit_out, delivery_out, deliveries_of,
                           delivered_qty, recompute_benefit_status, write_audit,
                           lock_row, clean, clean_link)

router = APIRouter(tags=["benefits"])


@router.post("/cooperations/{coop_id}/benefits", status_code=201)
def create_benefit(coop_id: str, body: schemas.BenefitIn, db=Depends(get_db)):
    c = db.get(models.Cooperation, coop_id)
    if not c or c.deleted_at:
        raise not_found("合作")
    if not body.direction:
        raise err("direction_required", "生成权益必须明确方向（receivable 待收 / payable 待交）")
    if body.direction not in ("receivable", "payable"):
        raise err("direction_invalid", "direction 只能是 receivable 或 payable")
    if not body.quantity or body.quantity <= 0:
        raise err("quantity_required", "生成权益必须填写数量（大于 0）")
    if not body.due_date:
        raise err("due_date_required", "生成权益必须填写期限/约定日期")
    if c.stage != "已确认":
        raise err("cooperation_not_confirmed", "合作未确认，不能生成权益")
    b = models.Benefit(cooperation_id=coop_id, event_id=c.event_id, status="待交付",
                       **body.model_dump())
    db.add(b); db.commit(); db.refresh(b)
    return benefit_out(db, b)


@router.get("/benefits")
def list_benefits(event_id: str | None = None, direction: str | None = None,
                  status: str | None = None, db=Depends(get_db)):
    stmt = select(models.Benefit).where(models.Benefit.deleted_at.is_(None))
    if event_id:
        stmt = stmt.where(models.Benefit.event_id == event_id)
    if direction:
        stmt = stmt.where(models.Benefit.direction == direction)
    if status:
        stmt = stmt.where(models.Benefit.status == status)
    return [benefit_out(db, b)
            for b in db.scalars(stmt.order_by(models.Benefit.due_date)).all()]


@router.get("/benefits/{benefit_id}")
def get_benefit(benefit_id: str, db=Depends(get_db)):
    b = db.get(models.Benefit, benefit_id)
    if not b or b.deleted_at:
        raise not_found("权益")
    out = benefit_out(db, b)
    out["deliveries"] = [delivery_out(d) for d in deliveries_of(db, b.id)]
    return out


@router.post("/benefits/{benefit_id}/deliveries", status_code=201)
def create_delivery(benefit_id: str, body: schemas.DeliveryIn, db=Depends(get_db)):
    if body.quantity <= 0:
        raise err("delivery_quantity_invalid", "交付数量必须大于 0")
    # 锁权益行后重算剩余可交付，并发交付不超量
    b = lock_row(db, models.Benefit, benefit_id, "权益")
    if b.status in ("已取消", "已验收"):
        raise err("benefit_closed", f"权益已{b.status[1:]}，不可再交付")
    remaining = b.quantity - delivered_qty(db, b.id)
    if body.quantity > remaining:
        raise err("delivery_exceeds_remaining",
                  f"交付数量 {body.quantity} 超过剩余可交付 {remaining}")
    if body.voucher_type == "asset_version":
        asset = next((a for a in stubs.ASSET_VERSIONS if a["id"] == body.voucher_ref), None)
        if asset is None:
            raise err("asset_not_found", "素材版本不存在")
        if not asset["approved"]:
            raise err("asset_not_approved", "未审核的素材版本不可作交付凭证")
    elif body.voucher_type == "publish_receipt":
        receipt = next((r for r in stubs.PUBLISH_RECEIPTS if r["id"] == body.voucher_ref), None)
        if receipt is None:
            raise err("receipt_not_found", "发布回执不存在")
    elif body.voucher_type in ("link", "image"):
        body.voucher_url = clean_link(
            body.voucher_url, "voucher_required", "链接/图片凭证必须提供 voucher_url",
            "voucher_url_invalid", "凭证链接格式不正确（须为 http/https 链接）")
    else:
        raise err("voucher_type_invalid", "voucher_type 只能是 link/image/asset_version/publish_receipt")
    d = models.Delivery(benefit_id=benefit_id, review_status="待验收", **body.model_dump())
    db.add(d); db.flush()
    recompute_benefit_status(db, b)
    write_audit(db, "delivery", d.id, "submit", body.submitted_by,
                f"benefit={b.id} qty={body.quantity} voucher={body.voucher_type}")
    db.commit(); db.refresh(d)
    out = delivery_out(d)
    out["benefit"] = benefit_out(db, b)
    return out


def _lock_delivery_and_benefit(db, delivery_id):
    if db.bind.dialect.name == "sqlite":
        # 首条语句即 UPDATE 取写锁（避免先 SELECT 持共享锁与写事务互等）
        benefit_id_sq = select(models.Delivery.benefit_id).where(
            models.Delivery.id == delivery_id,
            models.Delivery.deleted_at.is_(None)).scalar_subquery()
        result = db.execute(update(models.Benefit).where(
            models.Benefit.id == benefit_id_sq,
            models.Benefit.deleted_at.is_(None))
            .values(updated_at=models.Benefit.updated_at))
        if result.rowcount == 0:
            raise not_found("交付")
        db.execute(update(models.Delivery).where(
            models.Delivery.id == delivery_id)
            .values(updated_at=models.Delivery.updated_at))
        db.expire_all()
        d = db.get(models.Delivery, delivery_id)
        return d, db.get(models.Benefit, d.benefit_id)
    d = db.get(models.Delivery, delivery_id)
    if not d or d.deleted_at:
        raise not_found("交付")
    b = lock_row(db, models.Benefit, d.benefit_id, "权益")
    d = lock_row(db, models.Delivery, delivery_id, "交付")
    return d, b


@router.post("/deliveries/{delivery_id}/accept")
def accept_delivery(delivery_id: str, body: schemas.AcceptIn, db=Depends(get_db)):
    d, b = _lock_delivery_and_benefit(db, delivery_id)
    if b.status == "已取消":
        raise err("benefit_closed", "权益已取消，不可验收交付")
    if d.review_status == "已验收":
        raise err("delivery_already_accepted", "该交付已验收")
    if d.review_status != "待验收":
        raise err("delivery_not_pending", "只有待验收交付可验收")
    d.review_status = "已验收"
    d.reviewer = body.reviewer
    db.flush()
    recompute_benefit_status(db, b)
    write_audit(db, "delivery", d.id, "accept", body.reviewer, f"benefit={b.id}")
    db.commit(); db.refresh(d)
    out = delivery_out(d)
    out["benefit"] = benefit_out(db, b)
    return out


@router.post("/deliveries/{delivery_id}/reject")
def reject_delivery(delivery_id: str, body: schemas.RejectIn, db=Depends(get_db)):
    d, b = _lock_delivery_and_benefit(db, delivery_id)
    if b.status == "已取消":
        raise err("benefit_closed", "权益已取消，不可退回交付")
    if d.review_status != "待验收":
        raise err("delivery_not_pending", "只有待验收交付可退回")
    diff = clean(body.diff)
    if not diff:
        raise err("review_diff_required", "退回必须填写差异说明")
    d.review_status = "已退回"
    d.reviewer = body.reviewer
    d.review_diff = diff
    # 原凭证（voucher_url/voucher_ref）保留不删，可回查
    db.flush()
    recompute_benefit_status(db, b)
    write_audit(db, "delivery", d.id, "reject", body.reviewer, diff)
    db.commit(); db.refresh(d)
    out = delivery_out(d)
    out["benefit"] = benefit_out(db, b)
    return out


@router.post("/benefits/{benefit_id}/cancel")
def cancel_benefit(benefit_id: str, body: schemas.CancelBenefitIn, db=Depends(get_db)):
    b = db.get(models.Benefit, benefit_id)
    if not b or b.deleted_at:
        raise not_found("权益")
    reason = clean(body.reason)
    if not reason:
        raise err("cancel_reason_required", "取消权益必须填写原因")
    b.status = "已取消"
    b.cancel_reason = reason
    write_audit(db, "benefit", b.id, "cancel", body.actor, reason)
    db.commit(); db.refresh(b)
    return benefit_out(db, b)
