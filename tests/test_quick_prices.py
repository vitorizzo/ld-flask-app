"""Developer trial: authorization, real prices and barcode associations."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from extensions import db
from models import Articoli, Barcode, Menu, Role, FunctionAccessPolicy
from routes.developer import developer_bp
from tests import test_warehouse_price_filters as fixtures


class QuickPricesTests(unittest.TestCase):
    def setUp(self):
        fixtures.WarehousePriceFilterTests.setUp(self)
        self.client.application.register_blueprint(developer_bp, url_prefix='/developer')
        defaults = [column.server_default for column in Barcode.__table__.columns]
        try:
            for column in Barcode.__table__.columns:
                column.server_default = None
            db.metadata.create_all(db.engine, tables=[Barcode.__table__, Menu.__table__])
        finally:
            for column, default in zip(Barcode.__table__.columns, defaults):
                column.server_default = default
        db.session.add(Role(id=500, name='dev', weight=500))
        db.session.commit()
        self.user.max_role_weight = 500
        self.user.active_roles = [Role.query.filter_by(name='dev').one()]

    tearDown = fixtures.WarehousePriceFilterTests.tearDown

    def get(self, **params):
        return self.client.get('/developer/prezzi-rapidi/dati', query_string=params,
                               headers={'Content-Type': 'application/json'})

    def test_selected_list_zero_missing_and_no_unrequested_cost(self):
        result = self.get(q='Caffe')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        products = {p['code']: p for p in result.json['products']}
        self.assertEqual(products['A']['price'], '€. 0,000')
        self.assertEqual(products['D']['price'], '€. 15,000')
        self.assertIsNone(products['E']['price'])
        self.assertNotIn('costo', result.text)
        self.user.listino_prezzo = 'prezzo1'
        db.session.execute(Articoli.__table__.update().where(Articoli.cod_art == 'B').values(aliquota_iva=22, prezzo_3=None))
        db.session.commit()
        product = self.get(q='B').json['products'][0]
        self.assertEqual(product['price'], '€. 7,000')
        self.assertEqual(product['vat_price'], '€. 8,540')

    def test_empty_literal_search_and_missing_stock(self):
        self.assertEqual(self.get().json['products'], [])
        self.assertEqual(self.get(q='%').json['products'], [])
        self.assertEqual(self.get(q='_').json['products'], [])
        self.assertEqual(len(self.get(q='Caffe').json['products']), 5)
        self.assertEqual(self.get(q='x'*161).status_code, 400)

    def test_barcode_multiple_canonical_and_legacy_no_duplicate(self):
        db.session.execute(Barcode.__table__.insert(), [
            dict(id=1,cod_bar='800123',cod_art='A',id_art=2),
            dict(id=2,cod_bar='800123',cod_art='C',id_art=None),
            dict(id=3,cod_bar='800123',cod_art='B',id_art=None),
        ])
        db.session.commit()
        self.assertEqual([p['code'] for p in self.get(q='800123').json['products']], ['B','C'])
        self.assertEqual(self.get(q='80012').json['products'], [])

    def test_pagination_without_count_or_full_catalog(self):
        db.session.execute(Articoli.__table__.insert(), [dict(id_art=100+i,cod_art=f'P{i:02}',descrizione=f'Prosecco {i:02}') for i in range(24)])
        db.session.commit()
        first = self.get(q='prosecco').json
        second = self.get(q='prosecco', page=2).json
        self.assertEqual(len(first['products']),20)
        self.assertTrue(first['has_more'])
        self.assertEqual(len(second['products']),4)
        self.assertFalse(second['has_more'])
        self.assertEqual(self.get(q='prosecco',page=-1).json['page'],1)

    def test_staff_and_policy_override_cannot_access_trial(self):
        self.user.max_role_weight = 40
        self.user.active_roles = [Role.query.filter_by(name='office').one()]
        policy = FunctionAccessPolicy(function_key='developer.quick_prices_data', label='Test', mode='minimum', minimum_role_id=self.user.active_roles[0].id)
        db.session.add(policy); db.session.commit()
        self.assertEqual(self.get(q='Caffe').status_code,403)
        self.assertEqual(self.client.get('/developer/prezzi-rapidi',headers={'Content-Type':'application/json'}).status_code,403)
        with self.client.session_transaction() as session:
            session.clear()
        self.assertNotEqual(self.get(q='Caffe').status_code,200)

    def test_page_uses_trial_template_and_no_store(self):
        with patch('routes.developer.render_template', return_value='trial') as render:
            response = self.client.get('/developer/prezzi-rapidi')
        render.assert_called_once_with('developer/quick_prices.html')
        self.assertEqual(response.headers['Cache-Control'],'no-store')

    def test_menu_migration_idempotence_and_downgrade(self):
        path=Path(__file__).parents[1]/'migrations/versions/zf4a5b6c7d8e_quick_prices_developer_menu.py'
        spec=importlib.util.spec_from_file_location('quick_prices_migration',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade();module.upgrade()
                rows=conn.execute(text("SELECT * FROM menus WHERE route='/developer/prezzi-rapidi'")).mappings().all()
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0]['minimum_role_id'],500)
                parent=conn.execute(text('SELECT name FROM menus WHERE id=:id'),dict(id=rows[0]['parent_id'])).scalar()
                self.assertEqual(parent,'Developer')
                module.downgrade()
                self.assertEqual(conn.execute(text("SELECT count(*) FROM menus WHERE route='/developer/prezzi-rapidi'")).scalar(),0)


if __name__ == '__main__':
    unittest.main()
