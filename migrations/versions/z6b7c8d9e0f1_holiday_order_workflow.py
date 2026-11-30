"""Versioned holiday proposals, packing compositions and progress."""
from alembic import op
import sqlalchemy as sa

revision = 'z6b7c8d9e0f1'
down_revision = 'z5a6b7c8d9e0'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('holiday_order_cards',sa.Column('delivered_count',sa.Integer,nullable=False,server_default='0'))
    op.create_table('holiday_order_proposals',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('card_id',sa.Integer,sa.ForeignKey('holiday_order_cards.id',ondelete='CASCADE'),nullable=False),
        sa.Column('kind',sa.String(20),nullable=False),sa.Column('status',sa.String(20),nullable=False),
        sa.Column('quantity',sa.Integer,nullable=False),sa.Column('budget',sa.Numeric(12,2),nullable=False),
        sa.Column('note',sa.Text,nullable=False),sa.Column('prepared_base',sa.Integer,nullable=False),
        sa.Column('compositions',sa.JSON,nullable=False),sa.Column('prepared',sa.JSON,nullable=False),
        sa.Column('created_at',sa.DateTime,nullable=False),sa.Column('approved_at',sa.DateTime))
    op.create_index('ix_holiday_order_proposals_card_id','holiday_order_proposals',['card_id'])
    op.create_table('holiday_order_progress',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('card_id',sa.Integer,sa.ForeignKey('holiday_order_cards.id',ondelete='CASCADE'),nullable=False),
        sa.Column('proposal_id',sa.Integer,sa.ForeignKey('holiday_order_proposals.id',ondelete='RESTRICT')),
        sa.Column('composition_key',sa.String(40)),sa.Column('kind',sa.String(20),nullable=False),
        sa.Column('quantity',sa.Integer,nullable=False),sa.Column('note',sa.String(1000),nullable=False),
        sa.Column('created_at',sa.DateTime,nullable=False))
    op.create_index('ix_holiday_order_progress_card_id','holiday_order_progress',['card_id'])


def downgrade():
    op.drop_table('holiday_order_progress')
    op.drop_table('holiday_order_proposals')
    op.drop_column('holiday_order_cards','delivered_count')
