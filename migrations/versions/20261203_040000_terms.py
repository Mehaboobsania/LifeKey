"""terms acceptance

Revision ID: f5d6e7f8a9b0
Revises: e4c5d6e7f8a9
Create Date: 2026-12-03 04:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = 'f5d6e7f8a9b0'
down_revision = 'e4c5d6e7f8a9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as b:
        b.add_column(sa.Column('terms_accepted_at', sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column('terms_version', sa.String(length=16), nullable=False, server_default=''))


def downgrade() -> None:
    with op.batch_alter_table('users') as b:
        b.drop_column('terms_version')
        b.drop_column('terms_accepted_at')
