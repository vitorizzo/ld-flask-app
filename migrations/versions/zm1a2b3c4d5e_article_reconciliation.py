"""Add article archive and the developer reconciliation utility."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "zm1a2b3c4d5e"
down_revision = "zl0a1b2c3d4e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("articoli", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("articoli", sa.Column("archived_by", sa.Integer(), nullable=True))
    op.add_column("articoli", sa.Column("archive_note", sa.String(length=255), nullable=True))
    op.create_index("ix_articoli_archived_at", "articoli", ["archived_at"])
    op.create_foreign_key("fk_articoli_archived_by_user", "articoli", "user", ["archived_by"], ["id"], ondelete="SET NULL")

    op.create_table(
        "article_reconciliation_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("source_codes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_count", sa.Integer(), nullable=False),
        sa.Column("article_count", sa.Integer(), nullable=False),
        sa.Column("missing_count", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["user.id"], name="fk_article_reconciliation_runs_created_by_user", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_article_reconciliation_runs"),
    )
    op.create_table(
        "article_maintenance_actions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("cod_art", sa.String(length=255), nullable=False),
        sa.Column("target_code", sa.String(length=255), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("performed_by", sa.Integer(), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["article_reconciliation_runs.id"], name="fk_article_maintenance_actions_run_id_article_reconciliation_runs", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["performed_by"], ["user.id"], name="fk_article_maintenance_actions_performed_by_user", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_article_maintenance_actions"),
    )
    op.create_index("ix_article_maintenance_actions_run_id", "article_maintenance_actions", ["run_id"])
    op.create_index("ix_article_maintenance_actions_cod_art", "article_maintenance_actions", ["cod_art"])
    op.create_index("ix_article_maintenance_actions_code_created", "article_maintenance_actions", ["cod_art", "created_at"])

    conn = op.get_bind()
    menus = sa.Table("menus", sa.MetaData(), autoload_with=conn)
    roles = sa.Table("roles", sa.MetaData(), autoload_with=conn)
    role = conn.execute(sa.select(roles.c.id, roles.c.weight).where(
        sa.func.lower(roles.c.name).in_(["dev", "developer"])
    ).order_by(sa.case((sa.func.lower(roles.c.name) == "dev", 0), else_=1)).limit(1)).first()
    if role is None:
        raise RuntimeError("Ruolo dev richiesto per Utility articoli.")
    developer_id = conn.execute(sa.select(menus.c.id).where(
        sa.func.lower(menus.c.name) == "developer", menus.c.parent_id.is_(None)
    ).order_by(menus.c.id).limit(1)).scalar()
    if developer_id is None:
        max_order = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0))).scalar()
        developer_id = conn.execute(menus.insert().values(
            name="Developer", weight=role.weight, minimum_role_id=role.id,
            sort_order=max_order + 1, parent_id=None, route=None,
            is_active=True, is_visible=True, item_type="link",
        ).returning(menus.c.id)).scalar()
    utility_id = conn.execute(sa.select(menus.c.id).where(
        sa.func.lower(menus.c.name) == "utility", menus.c.parent_id == developer_id
    ).order_by(menus.c.id).limit(1)).scalar()
    if utility_id is None:
        sort = conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order), 0)).where(
            menus.c.parent_id == developer_id
        )).scalar()
        utility_id = conn.execute(menus.insert().values(
            name="Utility", weight=role.weight, minimum_role_id=role.id,
            sort_order=sort + 1, parent_id=developer_id, route=None,
            is_active=True, is_visible=True, item_type="link",
        ).returning(menus.c.id)).scalar()
    values = dict(name="Articoli non più in gestionale", weight=role.weight,
                  minimum_role_id=role.id, sort_order=1, parent_id=utility_id,
                  route="/developer/utility/articoli-non-gestionale",
                  is_active=True, is_visible=True, item_type="link")
    existing = conn.execute(sa.select(menus.c.id).where(menus.c.route == values["route"])).scalar()
    if existing is None:
        conn.execute(menus.insert().values(**values))
    else:
        conn.execute(menus.update().where(menus.c.id == existing).values(**values))


def downgrade():
    conn = op.get_bind()
    menus = sa.Table("menus", sa.MetaData(), autoload_with=conn)
    conn.execute(menus.delete().where(menus.c.route == "/developer/utility/articoli-non-gestionale"))
    utility = conn.execute(sa.select(menus.c.id).where(
        sa.func.lower(menus.c.name) == "utility", menus.c.route.is_(None)
    )).scalar()
    if utility is not None and not conn.execute(sa.select(menus.c.id).where(menus.c.parent_id == utility)).first():
        conn.execute(menus.delete().where(menus.c.id == utility))
    op.drop_index("ix_article_maintenance_actions_code_created", table_name="article_maintenance_actions")
    op.drop_index("ix_article_maintenance_actions_cod_art", table_name="article_maintenance_actions")
    op.drop_index("ix_article_maintenance_actions_run_id", table_name="article_maintenance_actions")
    op.drop_table("article_maintenance_actions")
    op.drop_table("article_reconciliation_runs")
    op.drop_constraint("fk_articoli_archived_by_user", "articoli", type_="foreignkey")
    op.drop_index("ix_articoli_archived_at", table_name="articoli")
    op.drop_column("articoli", "archive_note")
    op.drop_column("articoli", "archived_by")
    op.drop_column("articoli", "archived_at")
