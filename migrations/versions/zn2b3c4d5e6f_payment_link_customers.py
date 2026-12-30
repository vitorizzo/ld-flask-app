"""Associate PayByLink with customers and accounting cases, preserving existing links."""
from alembic import op
import sqlalchemy as sa

revision = "zn2b3c4d5e6f"
down_revision = "zm1a2b3c4d5e"
branch_labels = None
depends_on = None


def upgrade():
    # Imports historically call create_all; reuse columns only when already present.
    columns = {c['name'] for c in sa.inspect(op.get_bind()).get_columns('administration_payment_links')}
    with op.batch_alter_table('administration_payment_links') as batch:
        if 'registry_id' not in columns:
            batch.add_column(sa.Column('registry_id', sa.Integer(), nullable=True))
            batch.create_foreign_key('fk_payment_link_registry', 'business_registries', ['registry_id'], ['id'], ondelete='RESTRICT')
            batch.create_index('ix_administration_payment_links_registry_id', ['registry_id'])
        if 'payment_case_id' not in columns:
            batch.add_column(sa.Column('payment_case_id', sa.BigInteger(), nullable=True))
            batch.create_foreign_key('fk_payment_link_case', 'customer_payment_cases', ['payment_case_id'], ['id'], ondelete='RESTRICT')
            batch.create_unique_constraint('uq_administration_payment_links_payment_case_id', ['payment_case_id'])
        for name, kind in [('provider_environment', sa.String(16)), ('status_checked_at', sa.DateTime(timezone=True)), ('status_check_error', sa.String(255))]:
            if name not in columns:
                batch.add_column(sa.Column(name, kind, nullable=True))
    with op.batch_alter_table('customer_payment_cases') as batch:
        batch.alter_column('registry_id', existing_type=sa.Integer(), nullable=True)
        checks = sa.inspect(op.get_bind()).get_check_constraints('customer_payment_cases')
        if not any(c['name'] == 'ck_customer_payment_cases_payment_case_customer' for c in checks):
            batch.create_check_constraint('payment_case_customer', "registry_id IS NOT NULL OR case_type = 'payment_link'")


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM customer_payment_cases WHERE registry_id IS NULL LIMIT 1')).first():
        raise RuntimeError('Associare i clienti delle pratiche prima del downgrade; nessun dato viene cancellato.')
    with op.batch_alter_table('customer_payment_cases') as batch:
        batch.drop_constraint('ck_customer_payment_cases_payment_case_customer', type_='check')
        batch.alter_column('registry_id', existing_type=sa.Integer(), nullable=False)
    with op.batch_alter_table('administration_payment_links') as batch:
        batch.drop_constraint('fk_payment_link_registry', type_='foreignkey')
        batch.drop_constraint('fk_payment_link_case', type_='foreignkey')
        batch.drop_constraint('uq_administration_payment_links_payment_case_id', type_='unique')
        batch.drop_index('ix_administration_payment_links_registry_id')
        for name in ['registry_id', 'payment_case_id', 'provider_environment', 'status_checked_at', 'status_check_error']:
            batch.drop_column(name)
