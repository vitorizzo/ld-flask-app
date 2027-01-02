"""Conserva la formula dei conteggi anche nello storico."""
from alembic import op
import sqlalchemy as sa

revision = "af71c9d2b830"
down_revision = "zn2b3c4d5e6f"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("inventario_righe", "inventario_righe_versioni"):
        op.add_column(table, sa.Column("formula_quantita", sa.Text(), nullable=True))


def downgrade():
    for table in ("inventario_righe_versioni", "inventario_righe"):
        op.drop_column(table, "formula_quantita")
