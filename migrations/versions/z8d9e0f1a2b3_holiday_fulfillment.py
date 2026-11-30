"""Split deliveries, product availability and shortage history."""
from alembic import op
import sqlalchemy as sa

revision='z8d9e0f1a2b3'
down_revision='z7c8d9e0f1a2'
branch_labels=None
depends_on=None


def upgrade():
    with op.batch_alter_table('holiday_order_sections') as batch:
        batch.add_column(sa.Column('code',sa.String(40)))
        batch.create_unique_constraint('uq_holiday_order_section_code',['code'])
    for name,code in [('In attesa di prodotti','waiting_products'),('Completati','completed'),('In lavorazione','processing'),('Fatturazione','billing'),('Consegna','delivery')]:
        op.execute(sa.text('UPDATE holiday_order_sections SET code=:code WHERE lower(name)=:name').bindparams(code=code,name=name.lower()))
    op.create_table('holiday_order_deliveries',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('card_id',sa.Integer,sa.ForeignKey('holiday_order_cards.id',ondelete='CASCADE'),nullable=False),
        sa.Column('quantity',sa.Integer,nullable=False),sa.Column('requested_date',sa.Date),
        sa.Column('place',sa.String(300),nullable=False),sa.Column('method',sa.String(20),nullable=False),
        sa.Column('delivered_count',sa.Integer,nullable=False,server_default='0'))
    op.create_index('ix_holiday_order_deliveries_card_id','holiday_order_deliveries',['card_id'])
    # Preserve historical deliveries without inventing destinations for the rest.
    op.execute("""INSERT INTO holiday_order_deliveries (card_id,quantity,requested_date,place,method,delivered_count)
        SELECT id,delivered_count,expected_date,'Da definire (consegne pregresse)','delivery',delivered_count
        FROM holiday_order_cards WHERE delivered_count>0""")
    with op.batch_alter_table('holiday_order_progress') as batch:
        batch.add_column(sa.Column('delivery_id',sa.Integer))
        batch.create_foreign_key('fk_holiday_progress_delivery','holiday_order_deliveries',['delivery_id'],['id'],ondelete='RESTRICT')
    op.create_table('holiday_order_supplies',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('card_id',sa.Integer,sa.ForeignKey('holiday_order_cards.id',ondelete='CASCADE'),nullable=False),
        sa.Column('product_key',sa.String(64),nullable=False),sa.Column('buckets',sa.JSON,nullable=False),
        sa.UniqueConstraint('card_id','product_key',name='uq_holiday_order_supply_product'))
    op.create_index('ix_holiday_order_supplies_card_id','holiday_order_supplies',['card_id'])
    op.create_table('holiday_order_supply_events',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('card_id',sa.Integer,sa.ForeignKey('holiday_order_cards.id',ondelete='CASCADE'),nullable=False),
        sa.Column('product_key',sa.String(64),nullable=False),sa.Column('action',sa.String(30),nullable=False),
        sa.Column('message',sa.Text,nullable=False),sa.Column('before',sa.JSON,nullable=False),sa.Column('after',sa.JSON,nullable=False),
        sa.Column('created_at',sa.DateTime,nullable=False))
    op.create_index('ix_holiday_order_supply_events_card_id','holiday_order_supply_events',['card_id'])


def downgrade():
    op.drop_table('holiday_order_supply_events');op.drop_table('holiday_order_supplies')
    with op.batch_alter_table('holiday_order_progress') as batch:
        batch.drop_constraint('fk_holiday_progress_delivery',type_='foreignkey');batch.drop_column('delivery_id')
    op.drop_table('holiday_order_deliveries')
    with op.batch_alter_table('holiday_order_sections') as batch:
        batch.drop_constraint('uq_holiday_order_section_code',type_='unique');batch.drop_column('code')
