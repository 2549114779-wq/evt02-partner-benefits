"""event cancellation persistence (rework round 1)

Revision ID: b7c9d1e2f304
Revises: 8ad8f3c2a895
Create Date: 2026-12-23
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b7c9d1e2f304'
down_revision: Union[str, None] = '8ad8f3c2a895'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('event_cancellations',
        sa.Column('event_id', sa.String(length=36), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False),
        sa.Column('source', sa.String(length=60), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'))
    op.create_index(op.f('ix_event_cancellations_event_id'), 'event_cancellations', ['event_id'])
    op.create_index(op.f('ix_event_cancellations_status'), 'event_cancellations', ['status'])
    op.add_column('agreement_allocations',
        sa.Column('pending_business_confirmation', sa.Boolean(),
                  nullable=False, server_default=sa.false()))
    op.add_column('agreement_allocations',
        sa.Column('cancellation_id', sa.String(length=36), nullable=True))
    op.create_index(op.f('ix_agreement_allocations_pending_business_confirmation'),
                    'agreement_allocations', ['pending_business_confirmation'])
    op.create_index(op.f('ix_agreement_allocations_cancellation_id'),
                    'agreement_allocations', ['cancellation_id'])


def downgrade() -> None:
    op.drop_index(op.f('ix_agreement_allocations_cancellation_id'), table_name='agreement_allocations')
    op.drop_index(op.f('ix_agreement_allocations_pending_business_confirmation'), table_name='agreement_allocations')
    op.drop_column('agreement_allocations', 'cancellation_id')
    op.drop_column('agreement_allocations', 'pending_business_confirmation')
    op.drop_index(op.f('ix_event_cancellations_status'), table_name='event_cancellations')
    op.drop_index(op.f('ix_event_cancellations_event_id'), table_name='event_cancellations')
    op.drop_table('event_cancellations')
