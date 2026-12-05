"""Developer draft: linked labels, print queue, catalog rules and Excel archive."""
import json
from pathlib import Path
from decimal import Decimal
import sqlalchemy as sa
from alembic import op
from tools.supplier_migration_compat import create_table_if_needed, create_index_if_needed

revision='zg5b6c7d8e9f'
down_revision='zf4a5b6c7d8e'
branch_labels=None
depends_on=None


def lines():
    return [sa.Column('riga_'+str(i),sa.String(255),nullable=False) for i in range(1,5)]


def upgrade():
    create_table_if_needed('product_labels',sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('base_code',sa.String(255),nullable=False),*lines(),
        sa.Column('prezzo',sa.Numeric(12,4),nullable=False),sa.Column('revision',sa.Integer,nullable=False),
        sa.Column('updated_at',sa.DateTime,nullable=False),sa.UniqueConstraint('base_code'),unique_keys=[['base_code']])
    create_table_if_needed('product_label_articles',
        sa.Column('article_code',sa.String(255),sa.ForeignKey('articoli.cod_art'),primary_key=True),
        sa.Column('label_id',sa.Integer,sa.ForeignKey('product_labels.id'),nullable=False))
    create_index_if_needed('ix_product_label_articles_label_id','product_label_articles',['label_id'])
    create_table_if_needed('label_catalog_companies',sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('name',sa.String(255),nullable=False),sa.Column('is_active',sa.Boolean,nullable=False),
        sa.UniqueConstraint('name'),unique_keys=[['name']])
    create_table_if_needed('label_catalog_keywords',sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('keyword',sa.String(255),nullable=False),sa.Column('normalized',sa.String(255),nullable=False),
        sa.Column('company_id',sa.Integer,sa.ForeignKey('label_catalog_companies.id'),nullable=True),
        sa.Column('is_active',sa.Boolean,nullable=False),sa.UniqueConstraint('normalized'),unique_keys=[['normalized']])
    create_table_if_needed('label_archive',sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('source_row',sa.Integer,nullable=False),*lines(),sa.Column('prezzo',sa.Numeric(12,4),nullable=True),
        sa.UniqueConstraint('source_row'),unique_keys=[['source_row']])
    create_table_if_needed('label_print_items',sa.Column('id',sa.Integer,primary_key=True),
        sa.Column('user_id',sa.Integer,sa.ForeignKey('user.id'),nullable=False),
        sa.Column('article_code',sa.String(255),sa.ForeignKey('articoli.cod_art'),nullable=False),
        sa.Column('label_id',sa.Integer,sa.ForeignKey('product_labels.id'),nullable=False),*lines(),
        sa.Column('prezzo',sa.Numeric(12,4),nullable=False),sa.Column('layout',sa.String(20),nullable=False),
        sa.Column('copies',sa.Integer,nullable=False),sa.Column('revision',sa.Integer,nullable=False),
        sa.Column('created_at',sa.DateTime,nullable=False))
    create_index_if_needed('ix_label_print_items_user_id','label_print_items',['user_id'])
    conn=op.get_bind()
    seed=json.loads((Path(__file__).parents[2]/'config/label_seed.json').read_text(encoding='utf8'))
    from tools.product_labels import normalize
    archive=sa.table('label_archive',sa.column('source_row'),*[sa.column('riga_'+str(i)) for i in range(1,5)],sa.column('prezzo',sa.Numeric(12,4)))
    existing=set(conn.execute(sa.select(archive.c.source_row)).scalars())
    rows=[{**row,'prezzo':Decimal(row['prezzo']) if row['prezzo'] is not None else None} for row in seed['archive'] if row['source_row'] not in existing]
    if rows:conn.execute(archive.insert(),rows)
    keywords=sa.table('label_catalog_keywords',sa.column('keyword'),sa.column('normalized'),sa.column('is_active',sa.Boolean),sa.column('company_id'))
    existing=set(conn.execute(sa.select(keywords.c.normalized)).scalars())
    rows=[dict(keyword=word,normalized=normalize(word),is_active=True,company_id=None) for word in seed['keywords'] if normalize(word) not in existing]
    if rows:conn.execute(keywords.insert(),rows)
    menus=sa.Table('menus',sa.MetaData(),autoload_with=conn)
    roles=sa.Table('roles',sa.MetaData(),autoload_with=conn)
    role=conn.execute(sa.select(roles.c.id,roles.c.weight).where(sa.func.lower(roles.c.name)=='dev')).first()
    parent=conn.execute(sa.select(menus.c.id).where(sa.func.lower(menus.c.name)=='developer',menus.c.parent_id.is_(None)).order_by(menus.c.id).limit(1)).scalar()
    if role and parent and not conn.execute(sa.select(menus.c.id).where(menus.c.route=='/developer/etichette')).first():
        sort=conn.execute(sa.select(sa.func.coalesce(sa.func.max(menus.c.sort_order),0)).where(menus.c.parent_id==parent)).scalar()
        conn.execute(menus.insert().values(name='Etichette — bozza',weight=role.weight,minimum_role_id=role.id,
            sort_order=sort+1,parent_id=parent,route='/developer/etichette',is_active=True,is_visible=True,item_type='link'))


def downgrade():
    op.execute(sa.text("DELETE FROM menus WHERE route='/developer/etichette'"))
    for table in ['label_print_items','product_label_articles','label_archive','label_catalog_keywords','label_catalog_companies','product_labels']:
        op.drop_table(table)
