"""store attachment content in the database

Revision ID: a7c3e91f5b20
Revises: d1f4a278c9b3
Create Date: 2026-12-22 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a7c3e91f5b20'
down_revision: Union[str, None] = 'd1f4a278c9b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('complaint_attachments', sa.Column('content', sa.LargeBinary(), nullable=True))
    op.create_index('ix_audit_logs_created_at', 'audit_logs', ['created_at'], unique=False)
    op.create_index('ix_notifications_user_read', 'notifications', ['user_id', 'read_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_notifications_user_read', table_name='notifications')
    op.drop_index('ix_audit_logs_created_at', table_name='audit_logs')
    op.drop_column('complaint_attachments', 'content')
