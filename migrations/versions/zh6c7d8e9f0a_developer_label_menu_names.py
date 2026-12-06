"""Hide the quick-price trial menu and rename the label draft entry."""
from alembic import op
import sqlalchemy as sa

revision = 'zh6c7d8e9f0a'
down_revision = 'zg5b6c7d8e9f'
branch_labels = None
depends_on = None


def upgrade():
    menus = sa.table('menus', sa.column('route'), sa.column('name'),
                     sa.column('is_active', sa.Boolean), sa.column('is_visible', sa.Boolean))
    op.get_bind().execute(menus.update().where(menus.c.route == '/developer/prezzi-rapidi')
                          .values(is_active=False, is_visible=False))
    op.get_bind().execute(menus.update().where(menus.c.route == '/developer/etichette')
                          .values(name='Stampa etichette \u2014 bozza'))


def downgrade():
    menus = sa.table('menus', sa.column('route'), sa.column('name'),
                     sa.column('is_active', sa.Boolean), sa.column('is_visible', sa.Boolean))
    op.get_bind().execute(menus.update().where(menus.c.route == '/developer/prezzi-rapidi')
                          .values(is_active=True, is_visible=True))
    op.get_bind().execute(menus.update().where(menus.c.route == '/developer/etichette')
                          .values(name='Etichette \u2014 bozza'))
