"""emergency PIN break-glass access (responders without an account)

Revision ID: b7f8a9b0c1d2
Revises: a6e7f8a9b0c1
Create Date: 2026-12-21 21:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = 'b7f8a9b0c1d2'
down_revision = 'a6e7f8a9b0c1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('patient_profiles') as b:
        b.add_column(sa.Column('emergency_pin_hash', sa.String(length=255), nullable=False, server_default=''))
        b.add_column(sa.Column('emergency_pin_set_at', sa.DateTime(timezone=True), nullable=True))
        b.add_column(sa.Column('emergency_pin_failures', sa.Integer(), nullable=False, server_default='0'))
        b.add_column(sa.Column('emergency_pin_locked_until', sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table('emergency_access_sessions') as b:
        b.add_column(sa.Column('access_method', sa.String(length=32), nullable=False, server_default='account'))


def downgrade() -> None:
    with op.batch_alter_table('emergency_access_sessions') as b:
        b.drop_column('access_method')
    with op.batch_alter_table('patient_profiles') as b:
        b.drop_column('emergency_pin_locked_until')
        b.drop_column('emergency_pin_failures')
        b.drop_column('emergency_pin_set_at')
        b.drop_column('emergency_pin_hash')
