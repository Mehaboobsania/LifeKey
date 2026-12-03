"""care tasks

Revision ID: d3b4c5d6e7f8
Revises: c2a3b4d5e6f7
Create Date: 2026-12-03 02:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = 'd3b4c5d6e7f8'
down_revision = 'c2a3b4d5e6f7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'care_tasks',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('patient_id', sa.String(length=32), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False, server_default=''),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='open'),
        sa.Column('created_by', sa.String(length=32), nullable=True),
        sa.Column('assigned_to', sa.String(length=32), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['assigned_to'], ['users.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.ForeignKeyConstraint(['patient_id'], ['patient_profiles.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_care_tasks_patient_id', 'care_tasks', ['patient_id'])


def downgrade() -> None:
    op.drop_index('ix_care_tasks_patient_id', table_name='care_tasks')
    op.drop_table('care_tasks')
