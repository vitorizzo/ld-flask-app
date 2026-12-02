"""Associate holiday delivery allocations with a package type."""
from alembic import op
import sqlalchemy as sa

revision = 'zb1c2d3e4f5a'
down_revision = 'za1b2c3d4e5f'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('holiday_order_deliveries', sa.Column('package_type_key', sa.String(length=64), nullable=True))


def downgrade():
    op.drop_column('holiday_order_deliveries', 'package_type_key')
