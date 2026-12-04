"""Persistent supplier card history (no unverifiable historical backfill)."""
from alembic import op
import sqlalchemy as sa
from tools.supplier_migration_compat import create_table_if_needed, create_index_if_needed

revision = 'zd2e3f4a5b6c'
down_revision = 'zc1d2e3f4a5b'
branch_labels = None
depends_on = None


def upgrade():
    create_table_if_needed('supplier_card_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('card_id', sa.Integer(), nullable=False),
        sa.Column('card_title', sa.String(200), nullable=False),
        sa.Column('actor_id', sa.Integer(), nullable=True),
        sa.Column('actor_name', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('action', sa.String(300), nullable=False),
        sa.Column('changes', sa.JSON(), nullable=False))
    create_index_if_needed('ix_supplier_card_events_card_id', 'supplier_card_events', ['card_id'])


def downgrade():
    op.drop_index('ix_supplier_card_events_card_id', table_name='supplier_card_events')
    op.drop_table('supplier_card_events')
