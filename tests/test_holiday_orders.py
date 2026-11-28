import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from flask import Flask
from sqlalchemy import create_engine, text
from alembic.migration import MigrationContext
from alembic.operations import Operations
from extensions import db
from models import HolidayOrderColumn, HolidayOrderCard, Role, FunctionAccessPolicy
from routes.holiday_orders import holiday_orders_bp
import test_supplier_board  # SQLite compiler for the project's JSONB types.


class HolidayOrderTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(TESTING=True,SQLALCHEMY_DATABASE_URI='sqlite://')
        db.init_app(self.app);self.app.register_blueprint(holiday_orders_bp,url_prefix='/holiday-orders')
        self.ctx=self.app.app_context();self.ctx.push()
        db.metadata.create_all(db.engine,tables=[m.__table__ for m in [Role,FunctionAccessPolicy,HolidayOrderColumn,HolidayOrderCard]])
        db.session.add(Role(id=1,name='office',weight=40))
        db.session.add_all([HolidayOrderColumn(id=1,name='Da preparare',order_index=0),HolidayOrderColumn(id=2,name='Pronti',order_index=1)])
        db.session.commit()
        self.user=SimpleNamespace(active_roles=[SimpleNamespace(id=1,name='office',weight=40)],max_role_weight=40)
        self.auth=patch('tools.role_required.get_current_user',return_value=self.user);self.auth.start()
        self.client=self.app.test_client()

    def tearDown(self):
        self.auth.stop();db.session.remove();self.ctx.pop()

    def create(self,**extra):
        return self.client.post('/holiday-orders/api/board/cards',json=dict(title='Cesto Rossi',column_id=1,customer='Rossi',holiday='Natale 2026',order_text='2 confezioni',**extra))

    def test_persistence_move_archive_restore_and_conflict(self):
        response=self.create(expected_date='2026-12-23');self.assertEqual(response.status_code,201)
        card=response.json['card'];endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        moved=self.client.put(endpoint,json=dict(column_id=2,revision=card['revision']))
        self.assertEqual(moved.status_code,200);self.assertEqual(moved.json['card']['order_text'],'2 confezioni')
        self.assertEqual(self.client.put(endpoint,json=dict(notes='stale',revision=1)).status_code,409)
        archived=self.client.put(endpoint,json=dict(is_archived=True,revision=2));self.assertEqual(archived.status_code,200)
        self.assertEqual(self.client.get('/holiday-orders/api/board').json['cards'],[])
        self.assertEqual(len(self.client.get('/holiday-orders/api/board?archived=1').json['cards']),1)
        self.assertEqual(self.client.put(endpoint,json=dict(is_archived=False,revision=3)).status_code,200)
        self.assertEqual(len(self.client.get('/holiday-orders/api/board').json['cards']),1)

    def test_validation_does_not_mutate(self):
        for payload in [[],dict(title='',column_id=1),dict(title='X',column_id=True),dict(title='X',column_id=999),dict(title='X',column_id=1,expected_date='2026-02-30'),dict(title='X',column_id=1,notes=123),dict(title='X',column_id=1,is_archived='false')]:
            self.assertEqual(self.client.post('/holiday-orders/api/board/cards',json=payload).status_code,400)
        self.assertEqual(HolidayOrderCard.query.count(),0)
        self.assertEqual(self.client.put('/holiday-orders/api/board/cards/999',json={'revision':1}).status_code,404)

    def test_permissions(self):
        self.user.max_role_weight=30
        self.assertEqual(self.create().status_code,403)
        self.assertEqual(self.client.get('/holiday-orders/api/board',content_type='application/json').status_code,403)

    def test_template_compiles(self):
        root=Path(__file__).resolve().parents[1]/'templates'
        from jinja2 import Environment,FileSystemLoader
        template=Environment(loader=FileSystemLoader(root)).get_template('holiday_orders/board.html')
        self.assertIsNotNone(template)

    def test_migration_seed_menu_and_downgrade(self):
        path=Path(__file__).resolve().parents[1]/'migrations/versions/z5a6b7c8d9e0_holiday_orders.py'
        spec=importlib.util.spec_from_file_location('holiday_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT)'))
            conn.execute(text("INSERT INTO roles VALUES (10,'office')"))
            conn.execute(text('CREATE TABLE menus (name TEXT, weight INTEGER, minimum_role_id INTEGER, sort_order INTEGER, parent_id INTEGER, route TEXT, is_active BOOLEAN, is_visible BOOLEAN, item_type TEXT, id INTEGER PRIMARY KEY)'))
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM holiday_order_columns')).scalar(),4)
                self.assertEqual(conn.execute(text('SELECT minimum_role_id FROM menus')).scalar(),10)
                module.downgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM menus')).scalar(),0)
        engine.dispose()
