"""locations + location_id

Revision ID: c2a3b4d5e6f7
Revises: b1f2a3c4d5e6
Create Date: 2026-12-03 01:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = 'c2a3b4d5e6f7'
down_revision = 'b1f2a3c4d5e6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'locations',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('type', sa.String(length=32), nullable=False, server_default='hospital'),
        sa.Column('address', sa.String(length=512), nullable=False, server_default=''),
        sa.Column('city', sa.String(length=128), nullable=False, server_default=''),
        sa.Column('country', sa.String(length=128), nullable=False, server_default=''),
        sa.Column('phone', sa.String(length=32), nullable=False, server_default=''),
        sa.Column('geo_lat', sa.Float(), nullable=True),
        sa.Column('geo_lon', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('medical_events') as b:
        b.add_column(sa.Column('location_id', sa.String(length=32), nullable=True))
        b.create_foreign_key('fk_medical_events_location', 'locations', ['location_id'], ['id'])
    with op.batch_alter_table('consultations') as b:
        b.add_column(sa.Column('location_id', sa.String(length=32), nullable=True))
        b.create_foreign_key('fk_consultations_location', 'locations', ['location_id'], ['id'])
    with op.batch_alter_table('laboratory_results') as b:
        b.add_column(sa.Column('location_id', sa.String(length=32), nullable=True))
        b.create_foreign_key('fk_laboratory_results_location', 'locations', ['location_id'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('laboratory_results') as b:
        b.drop_constraint('fk_laboratory_results_location', type_='foreignkey')
        b.drop_column('location_id')
    with op.batch_alter_table('consultations') as b:
        b.drop_constraint('fk_consultations_location', type_='foreignkey')
        b.drop_column('location_id')
    with op.batch_alter_table('medical_events') as b:
        b.drop_constraint('fk_medical_events_location', type_='foreignkey')
        b.drop_column('location_id')
    op.drop_table('locations')
