"""Group the three boards and move native label printing to Strumenti."""
from alembic import op
import sqlalchemy as sa

revision = 'zj8e9f0a1b2c'
down_revision = 'zi7d8e9f0a1b'
branch_labels = None
depends_on = None

BOARDS = (
    ('/supplier-orders/board', 'Bacheca Ordini Fornitori'),
    ('/holiday-orders/board', 'Bacheca Pacchi Aziendali'),
    ('/kiosk/kiosk-ordini', 'Bacheca Ordini Clienti'),
)


def _root(conn, menus, name):
    return conn.execute(sa.select(menus.c.id).where(
        sa.func.lower(menus.c.name) == name.lower(), menus.c.parent_id.is_(None)
    ).order_by(menus.c.id).limit(1)).scalar()


def upgrade():
    conn = op.get_bind()
    metadata = sa.MetaData()
    menus = sa.Table('menus', metadata, autoload_with=conn)
    roles = sa.Table('roles', metadata, autoload_with=conn)
    strumenti = _root(conn, menus, 'Strumenti')
    if strumenti is None:
        raise RuntimeError('Menu Strumenti richiesto per lo spostamento delle etichette.')
    boards = _root(conn, menus, 'Bacheche')
    condition = menus.c.route.in_([route for route, _name in BOARDS])
    if boards is not None:
        condition = sa.or_(condition, menus.c.parent_id == boards)
    children = conn.execute(sa.select(
        menus.c.weight, menus.c.minimum_role_id, roles.c.weight.label('live_weight')
    ).select_from(menus.outerjoin(roles, roles.c.id == menus.c.minimum_role_id))
      .where(condition)).mappings().all()
    if not children:
        raise RuntimeError('Nessuna voce bacheca disponibile da raggruppare.')
    minimum = min(children, key=lambda row: row['live_weight'] if row['live_weight'] is not None else (row['weight'] or 0))
    access = dict(weight=minimum['live_weight'] if minimum['live_weight'] is not None else (minimum['weight'] or 0),
                  minimum_role_id=minimum['minimum_role_id'])
    if boards is None:
        last = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0))
                            .where(menus.c.parent_id.is_(None))).scalar()
        boards = conn.execute(menus.insert().values(name='Bacheche', parent_id=None, route=None,
            sort_order=last + 1, is_active=True, is_visible=True, item_type='link', **access)
            .returning(menus.c.id)).scalar()
    else:
        conn.execute(menus.update().where(menus.c.id == boards).values(
            name='Bacheche', is_active=True, is_visible=True, **access))
    for order, (route, name) in enumerate(BOARDS, start=1):
        conn.execute(menus.update().where(menus.c.route == route)
                     .values(name=name, parent_id=boards, sort_order=order * 10))
    labels = conn.execute(sa.select(menus.c.id, menus.c.parent_id).where(
        menus.c.route == '/developer/etichette')).all()
    for label in labels:
        values = dict(name='Stampa etichette', parent_id=strumenti)
        if label.parent_id != strumenti:
            last = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0))
                                .where(menus.c.parent_id == strumenti)).scalar()
            values['sort_order'] = last + 1
        conn.execute(menus.update().where(menus.c.id == label.id).values(**values))


def downgrade():
    conn = op.get_bind()
    menus = sa.Table('menus', sa.MetaData(), autoload_with=conn)
    original = (
        ('/supplier-orders/board', 'Bacheca fornitori', 'Strumenti', 10),
        ('/holiday-orders/board', 'Ordini festivit\u00e0', 'Strumenti', 87),
        ('/kiosk/kiosk-ordini', 'Visualizzazione stato ordini', 'Magazzino', 2),
        ('/developer/etichette', 'Stampa etichette \u2014 bozza', 'Developer', 7),
    )
    for route, name, parent, order in original:
        parent_id = _root(conn, menus, parent)
        if parent_id is None:
            raise RuntimeError(f'Menu {parent} richiesto per ripristinare la navigazione.')
        conn.execute(menus.update().where(menus.c.route == route)
                     .values(name=name, parent_id=parent_id, sort_order=order))
    boards = _root(conn, menus, 'Bacheche')
    if boards is not None and not conn.execute(sa.select(menus.c.id).where(
            menus.c.parent_id == boards).limit(1)).first():
        conn.execute(menus.delete().where(menus.c.id == boards))
