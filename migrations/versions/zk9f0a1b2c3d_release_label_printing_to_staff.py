"""Align production label-printing navigation and function policies with staff."""
from alembic import op
import sqlalchemy as sa

revision = 'zk9f0a1b2c3d'
down_revision = 'zj8e9f0a1b2c'
branch_labels = None
depends_on = None


def _set_role(name):
    conn = op.get_bind()
    metadata = sa.MetaData()
    roles = sa.Table('roles', metadata, autoload_with=conn)
    role = conn.execute(sa.select(roles.c.id, roles.c.weight).where(
        sa.func.lower(roles.c.name) == name).limit(1)).first()
    if role is None:
        raise RuntimeError(f'Ruolo {name} richiesto per la stampa etichette.')
    menus = sa.Table('menus', metadata, autoload_with=conn)
    conn.execute(menus.update().where(menus.c.route == '/developer/etichette')
                 .values(weight=role.weight, minimum_role_id=role.id))
    if sa.inspect(conn).has_table('function_access_policies'):
        policies = sa.Table('function_access_policies', metadata, autoload_with=conn)
        conn.execute(policies.update().where(policies.c.function_key.like('product\\_labels.%', escape='\\'))
                     .values(mode='minimum', minimum_role_id=role.id, allowed_role_ids=[]))


def upgrade():
    _set_role('staff')


def downgrade():
    _set_role('dev')
