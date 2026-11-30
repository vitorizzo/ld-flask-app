"""Holiday board category sections and initial/cancelled columns."""
from alembic import op
import sqlalchemy as sa

revision='z7c8d9e0f1a2'
down_revision='z6b7c8d9e0f1'
branch_labels=None
depends_on=None


def upgrade():
    sections=op.create_table('holiday_order_sections',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('name',sa.String(80),nullable=False,unique=True),
        sa.Column('order_index',sa.Integer,nullable=False))
    op.create_table('holiday_order_card_sections',
        sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('card_id',sa.Integer,sa.ForeignKey('holiday_order_cards.id',ondelete='CASCADE'),nullable=False),
        sa.Column('section_id',sa.Integer,sa.ForeignKey('holiday_order_sections.id',ondelete='RESTRICT'),nullable=False),
        sa.Column('content_html',sa.Text,nullable=False),
        sa.UniqueConstraint('card_id','section_id',name='uq_holiday_order_card_section'))
    op.create_index('ix_holiday_order_card_sections_card_id','holiday_order_card_sections',['card_id'])
    op.bulk_insert(sections,[dict(name=name,order_index=i) for i,name in enumerate(
        ['In attesa di prodotti','Completati','In lavorazione','Fatturazione','Consegna'])])
    op.execute("""INSERT INTO holiday_order_columns (name,order_index,is_terminal)
        SELECT 'In definizione', COALESCE(MIN(order_index),0)-1, false FROM holiday_order_columns
        HAVING NOT EXISTS (SELECT 1 FROM holiday_order_columns WHERE lower(trim(name))='in definizione')""")
    op.execute("""INSERT INTO holiday_order_columns (name,order_index,is_terminal)
        SELECT 'Annullati', COALESCE(MAX(order_index),0)+1, true FROM holiday_order_columns
        HAVING NOT EXISTS (SELECT 1 FROM holiday_order_columns WHERE lower(trim(name))='annullati')""")


def downgrade():
    # Preserve columns, including orders/customizations made after upgrade.
    op.drop_table('holiday_order_card_sections')
    op.drop_table('holiday_order_sections')
