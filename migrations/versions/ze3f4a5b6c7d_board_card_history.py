"""Persistent customer order and corporate package card history."""
from alembic import op
import sqlalchemy as sa
from tools.supplier_migration_compat import create_table_if_needed, create_index_if_needed

revision = 'ze3f4a5b6c7d'
down_revision = 'zd2e3f4a5b6c'
branch_labels = None
depends_on = None


def upgrade():
    create_table_if_needed('board_card_events',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('board',sa.String(20),nullable=False),
        sa.Column('card_id',sa.Integer(),nullable=False),
        sa.Column('card_title',sa.String(255),nullable=False),
        sa.Column('actor_id',sa.Integer(),nullable=True),
        sa.Column('actor_name',sa.String(255),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('action',sa.String(300),nullable=False),
        sa.Column('changes',sa.JSON(),nullable=False))
    create_index_if_needed('ix_board_card_events_board_card','board_card_events',['board','card_id','id'])


def downgrade():
    op.drop_table('board_card_events')
