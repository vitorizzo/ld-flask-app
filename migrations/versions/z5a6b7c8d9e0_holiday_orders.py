"""Independent holiday orders board and menu entry."""
from alembic import op
import sqlalchemy as sa

revision = 'z5a6b7c8d9e0'
down_revision = 'z4f5a6b7c8d9'
branch_labels = None
depends_on = None


def upgrade():
    columns = op.create_table('holiday_order_columns',
        sa.Column('id',sa.Integer,primary_key=True), sa.Column('name',sa.String(64),nullable=False),
        sa.Column('order_index',sa.Integer,nullable=False),
        sa.Column('is_terminal',sa.Boolean,nullable=False,server_default=sa.false()))
    op.create_table('holiday_order_cards',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('column_id',sa.Integer,sa.ForeignKey('holiday_order_columns.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('title',sa.String(200),nullable=False),
        *[sa.Column(name,sa.String(size),nullable=False,server_default='') for name,size in
          [('customer',200),('phone',80),('holiday',100),('reference',160)]],
        sa.Column('expected_date',sa.Date),
        sa.Column('order_text',sa.Text,nullable=False,server_default=''),
        sa.Column('notes',sa.Text,nullable=False,server_default=''),
        sa.Column('is_archived',sa.Boolean,nullable=False,server_default=sa.false()),
        sa.Column('revision',sa.Integer,nullable=False,server_default='1'),
        sa.Column('created_at',sa.DateTime,nullable=False,server_default=sa.func.now()),
        sa.Column('updated_at',sa.DateTime,nullable=False,server_default=sa.func.now()))
    op.create_index('ix_holiday_order_cards_column_id','holiday_order_cards',['column_id'])
    op.bulk_insert(columns,[dict(name=name,order_index=i,is_terminal=i==3) for i,name in
                           enumerate(['Da preparare','In preparazione','Pronti','Consegnati'])])
    op.execute("""INSERT INTO menus (name, weight, minimum_role_id, sort_order, parent_id, route, is_active, is_visible, item_type)
        SELECT 'Ordini festività', 40, (SELECT id FROM roles WHERE lower(name)='office' LIMIT 1), 87,
          (SELECT parent_id FROM menus WHERE route='/supplier-orders/board' ORDER BY id LIMIT 1),
          '/holiday-orders/board', true, true, 'link'
        WHERE NOT EXISTS (SELECT 1 FROM menus WHERE route='/holiday-orders/board')""")


def downgrade():
    op.execute("DELETE FROM menus WHERE route='/holiday-orders/board'")
    op.drop_table('holiday_order_cards')
    op.drop_table('holiday_order_columns')
