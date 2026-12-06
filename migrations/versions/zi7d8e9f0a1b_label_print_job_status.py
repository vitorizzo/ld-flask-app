"""Persist label queue progress and the printer job used to confirm completion."""
from alembic import op
import sqlalchemy as sa
from tools.supplier_migration_compat import add_column_if_needed

revision = 'zi7d8e9f0a1b'
down_revision = 'zh6c7d8e9f0a'
branch_labels = None
depends_on = None


def upgrade():
    offline = op.get_context().as_sql
    existing = set() if offline else {c['name'] for c in sa.inspect(op.get_bind()).get_columns('label_print_items')}
    for column in (
        sa.Column('status', sa.String(20), nullable=False, server_default='queued'),
        sa.Column('job_id', sa.Integer, nullable=True),
        sa.Column('printer_host', sa.String(255), nullable=True),
        sa.Column('printer_queue', sa.String(255), nullable=True),
        sa.Column('printer_state', sa.Integer, nullable=True),
        sa.Column('error', sa.Text, nullable=True),
        sa.Column('submitted_at', sa.DateTime, nullable=True),
    ):
        add_column_if_needed('label_print_items', column)
    if offline or 'status' not in existing:
        op.execute(sa.text("UPDATE label_print_items SET status='error', error='Voce precedente senza esito tracciato: controlla la stampa prima di riprovare.'"))


def downgrade():
    with op.batch_alter_table('label_print_items') as batch:
        for column in ('submitted_at', 'error', 'printer_state', 'printer_queue', 'printer_host', 'job_id', 'status'):
            batch.drop_column(column)
