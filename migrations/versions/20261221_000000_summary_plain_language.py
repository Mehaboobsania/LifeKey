"""plain-language consultation summaries (patient language + english)

Revision ID: a6e7f8a9b0c1
Revises: f5d6e7f8a9b0
Create Date: 2026-12-21 00:00:00

"""
from alembic import op
import sqlalchemy as sa

revision = 'a6e7f8a9b0c1'
down_revision = 'f5d6e7f8a9b0'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('consultation_summaries') as b:
        b.add_column(sa.Column('plain_summary', sa.Text(), nullable=False, server_default=''))
        b.add_column(sa.Column('plain_summary_english', sa.Text(), nullable=False, server_default=''))
        b.add_column(sa.Column('plain_summary_language', sa.String(length=16), nullable=False, server_default='en'))


def downgrade() -> None:
    with op.batch_alter_table('consultation_summaries') as b:
        b.drop_column('plain_summary_language')
        b.drop_column('plain_summary_english')
        b.drop_column('plain_summary')
