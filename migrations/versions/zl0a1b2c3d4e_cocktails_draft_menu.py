"""Add the developer cocktail calculator draft menu."""
from alembic import op
import sqlalchemy as sa

revision = 'zl0a1b2c3d4e'
down_revision = 'zk9f0a1b2c3d'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    menus = sa.Table('menus', sa.MetaData(), autoload_with=conn)
    roles = sa.Table('roles', sa.MetaData(), autoload_with=conn)
    role = conn.execute(sa.select(roles.c.id, roles.c.weight).where(
        sa.func.lower(roles.c.name).in_(['dev', 'developer'])
    ).order_by(sa.case((sa.func.lower(roles.c.name) == 'dev', 0), else_=1)).limit(1)).first()
    if role is None:
        raise RuntimeError('Ruolo dev richiesto per il calcolo cocktail in bozza.')
    parent = conn.execute(sa.select(menus.c.id).where(
        sa.func.lower(menus.c.name) == 'developer', menus.c.parent_id.is_(None)
    ).order_by(menus.c.id).limit(1)).scalar()
    if parent is None:
        sort = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0))).scalar()
        parent = conn.execute(menus.insert().values(name='Developer', weight=role.weight,
            minimum_role_id=role.id, sort_order=sort+1, parent_id=None, route=None,
            is_active=True, is_visible=True, item_type='link').returning(menus.c.id)).scalar()
    if conn.execute(sa.select(menus.c.id).where(menus.c.route == '/developer/cocktails')).first():
        return
    sort = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0)).where(menus.c.parent_id == parent)).scalar()
    conn.execute(menus.insert().values(name='Calcolo cocktail - bozza', weight=role.weight,
        minimum_role_id=role.id, sort_order=sort+1, parent_id=parent,
        route='/developer/cocktails', is_active=True, is_visible=True, item_type='link'))


def downgrade():
    op.execute(sa.text("DELETE FROM menus WHERE route='/developer/cocktails'"))
