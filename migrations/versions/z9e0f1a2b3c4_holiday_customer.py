"""Link holiday order customers to the shared registry."""
from alembic import op
import sqlalchemy as sa

revision='z9e0f1a2b3c4'
down_revision='z8d9e0f1a2b3'
branch_labels=None
depends_on=None


def upgrade():
    with op.batch_alter_table('holiday_order_cards') as batch:
        batch.alter_column('customer',existing_type=sa.String(200),type_=sa.String(255),existing_nullable=False)
        batch.add_column(sa.Column('customer_id',sa.Integer))
        batch.create_foreign_key('fk_holiday_order_customer','business_registries',['customer_id'],['id'],ondelete='SET NULL')
        batch.create_index('ix_holiday_order_cards_customer_id',['customer_id'])


def downgrade():
    with op.batch_alter_table('holiday_order_cards') as batch:
        batch.drop_index('ix_holiday_order_cards_customer_id')
        batch.drop_constraint('fk_holiday_order_customer',type_='foreignkey')
        batch.drop_column('customer_id')
    # Keep expanded customer names: narrowing would truncate saved snapshots.
