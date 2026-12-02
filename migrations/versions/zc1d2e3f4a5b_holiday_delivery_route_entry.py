"""Link holiday delivery allocations to route order board entries."""
from alembic import op
import sqlalchemy as sa

revision = 'zc1d2e3f4a5b'
down_revision = 'zb1c2d3e4f5a'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('holiday_order_deliveries') as batch:
        batch.add_column(sa.Column('route_board_entry_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_holiday_delivery_route_entry', 'route_order_board_entries',
                                 ['route_board_entry_id'], ['id'], ondelete='SET NULL')
        batch.create_index('ix_holiday_order_deliveries_route_board_entry_id', ['route_board_entry_id'])


def downgrade():
    with op.batch_alter_table('holiday_order_deliveries') as batch:
        batch.drop_index('ix_holiday_order_deliveries_route_board_entry_id')
        batch.drop_constraint('fk_holiday_delivery_route_entry', type_='foreignkey')
        batch.drop_column('route_board_entry_id')
"""Link holiday delivery allocations to route order board entries."""
from alembic import op
import sqlalchemy as sa

revision = 'zc1d2e3f4a5b'
down_revision = 'zb1c2d3e4f5a'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('holiday_order_deliveries') as batch:
        batch.add_column(sa.Column('route_board_entry_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_holiday_delivery_route_entry', 'route_order_board_entries',
                                 ['route_board_entry_id'], ['id'], ondelete='SET NULL')
        batch.create_index('ix_holiday_order_deliveries_route_board_entry_id', ['route_board_entry_id'])


def downgrade():
    with op.batch_alter_table('holiday_order_deliveries') as batch:
        batch.drop_index('ix_holiday_order_deliveries_route_board_entry_id')
        batch.drop_constraint('fk_holiday_delivery_route_entry', type_='foreignkey')
        batch.drop_column('route_board_entry_id')
