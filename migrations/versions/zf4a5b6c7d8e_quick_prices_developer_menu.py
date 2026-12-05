"""Add the developer-only quick price search trial menu."""
from alembic import op
import sqlalchemy as sa

revision = 'zf4a5b6c7d8e'
down_revision = 'ze3f4a5b6c7d'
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
        raise RuntimeError('Ruolo dev richiesto per il menu Prezzi rapidi.')
    parent = conn.execute(sa.select(menus.c.id).where(
        sa.func.lower(menus.c.name) == 'developer', menus.c.parent_id.is_(None)
    ).order_by(menus.c.id).limit(1)).scalar()
    if parent is None:
        sort = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0))).scalar()
        parent = conn.execute(menus.insert().values(name='Developer', weight=role.weight,
            minimum_role_id=role.id, sort_order=sort+1, parent_id=None, route=None,
            is_active=True, is_visible=True, item_type='link').returning(menus.c.id)).scalar()
    if conn.execute(sa.select(menus.c.id).where(menus.c.route == '/developer/prezzi-rapidi')).first():
        return
    sort = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0)).where(menus.c.parent_id == parent)).scalar()
    conn.execute(menus.insert().values(name='Prezzi rapidi — prova', weight=role.weight,
        minimum_role_id=role.id, sort_order=sort+1, parent_id=parent,
        route='/developer/prezzi-rapidi', is_active=True, is_visible=True, item_type='link'))


def downgrade():
    op.execute(sa.text("DELETE FROM menus WHERE route='/developer/prezzi-rapidi'"))
