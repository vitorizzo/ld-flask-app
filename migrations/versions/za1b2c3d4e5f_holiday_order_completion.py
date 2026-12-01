"""Persist the day a holiday order is fully delivered."""
from alembic import op
import sqlalchemy as sa
from datetime import date

revision = 'za1b2c3d4e5f'
down_revision = 'z9e0f1a2b3c4'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('holiday_order_cards', sa.Column('completed_on', sa.Date(), nullable=True))
    bind = op.get_bind()
    rows = bind.execute(sa.text("""
        SELECT c.id, c.delivered_count,
          (SELECT p.quantity FROM holiday_order_proposals p
           WHERE p.card_id=c.id AND p.status='approved' ORDER BY p.id DESC LIMIT 1) AS quantity,
          (SELECT p.approved_at FROM holiday_order_proposals p
           WHERE p.card_id=c.id AND p.status='approved' ORDER BY p.id DESC LIMIT 1) AS approved_at,
          (SELECT MAX(g.created_at) FROM holiday_order_progress g
           WHERE g.card_id=c.id AND g.kind='delivered') AS delivered_at
        FROM holiday_order_cards c
    """)).mappings()
    for row in rows:
        if row['quantity'] and row['delivered_count'] >= row['quantity'] and row['delivered_at']:
            date_candidates = [str(value)[:10] for value in (row['delivered_at'], row['approved_at']) if value]
            delivered_on = date.fromisoformat(max(date_candidates))
            bind.execute(sa.text('UPDATE holiday_order_cards SET completed_on=:day WHERE id=:id'),
                         {'day': delivered_on, 'id': row['id']})


def downgrade():
    op.drop_column('holiday_order_cards', 'completed_on')
