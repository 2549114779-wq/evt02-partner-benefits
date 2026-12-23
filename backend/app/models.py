import uuid
from datetime import datetime, timezone, date
from sqlalchemy import String, Integer, DateTime, Date, Text, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def _uuid():
    return str(uuid.uuid4())


def _now():
    return datetime.now(timezone.utc)


class Common:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Org(Common, Base):
    __tablename__ = "orgs"
    name: Mapped[str] = mapped_column(String(200), index=True)
    contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class Cooperation(Common, Base):
    __tablename__ = "cooperations"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("orgs.id"), index=True)
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    topic: Mapped[str | None] = mapped_column(String(300), nullable=True)
    stage: Mapped[str] = mapped_column(String(30), default="推进中", index=True)
    next_step: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_step_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    evidence_link: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), default="CNY")
    items = relationship("CooperationItem", back_populates="cooperation")
    benefits = relationship("Benefit", back_populates="cooperation")


class CooperationItem(Common, Base):
    __tablename__ = "cooperation_items"
    cooperation_id: Mapped[str] = mapped_column(ForeignKey("cooperations.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    cooperation = relationship("Cooperation", back_populates="items")


class Benefit(Common, Base):
    __tablename__ = "benefits"
    cooperation_id: Mapped[str] = mapped_column(ForeignKey("cooperations.id"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    direction: Mapped[str] = mapped_column(String(20), index=True)
    benefit_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(200), nullable=True)
    receiver: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    executor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="待交付", index=True)
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cooperation = relationship("Cooperation", back_populates="benefits")
    deliveries = relationship("Delivery", back_populates="benefit")


class Delivery(Common, Base):
    __tablename__ = "deliveries"
    benefit_id: Mapped[str] = mapped_column(ForeignKey("benefits.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    voucher_type: Mapped[str] = mapped_column(String(40))
    voucher_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    voucher_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    submitted_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    review_status: Mapped[str] = mapped_column(String(30), default="待验收", index=True)
    reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    review_diff: Mapped[str | None] = mapped_column(Text, nullable=True)
    benefit = relationship("Benefit", back_populates="deliveries")


class AuditLog(Common, Base):
    __tablename__ = "audit_logs"
    entity: Mapped[str] = mapped_column(String(60), index=True)
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(60))
    actor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)


class AnnualAgreement(Common, Base):
    __tablename__ = "annual_agreements"
    org_id: Mapped[str] = mapped_column(ForeignKey("orgs.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    total_quantity: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), default="CNY")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    allocations = relationship("AgreementAllocation", back_populates="agreement")
    installments = relationship("Installment", back_populates="agreement")


class AgreementAllocation(Common, Base):
    __tablename__ = "agreement_allocations"
    agreement_id: Mapped[str] = mapped_column(ForeignKey("annual_agreements.id"), index=True)
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    # 活动取消后、商务确认回收/转移前为 True；落库，服务重启不丢
    pending_business_confirmation: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)
    cancellation_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    agreement = relationship("AnnualAgreement", back_populates="allocations")


class Installment(Common, Base):
    __tablename__ = "installments"
    agreement_id: Mapped[str] = mapped_column(ForeignKey("annual_agreements.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    agreed_amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    received_amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), default="CNY")
    agreed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    voucher_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    agreement = relationship("AnnualAgreement", back_populates="installments")


class Expense(Common, Base):
    __tablename__ = "expenses"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    category: Mapped[str] = mapped_column(String(120))
    budget_amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_amount_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), default="CNY")
    voucher_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class EventCancellation(Common, Base):
    """收到的 EVT-01 活动取消事件（落库）。

    status: 待商务确认 -> 已处理（全部受影响分配经商务确认回收/转移后）。
    服务重启后仍可查到待确认事项，不依赖进程内存。
    """
    __tablename__ = "event_cancellations"
    event_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(30), default="待商务确认", index=True)
    source: Mapped[str | None] = mapped_column(String(60), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
