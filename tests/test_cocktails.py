import unittest
from tools.cocktails import calculate, recipes


class CocktailCalculations(unittest.TestCase):
    def test_target_and_source_catalog(self):
        self.assertEqual(len(recipes()), 4)
        r = calculate(dict(recipe_id='negroni', mode='target', count=23))
        self.assertEqual(r['rows'][0]['needed'], '690')
        self.assertEqual(r['rows'][3]['needed'], '11.5')
        self.assertEqual(r['unquantified'], ['Ghiaccio'])

    def test_partial_stock_and_limiting(self):
        r = calculate(dict(recipe_id='negroni', mode='stock', ingredients={
            'gin':dict(stock='0,7', unit='l'), 'campari':dict(stock=50, unit='cl')}))
        self.assertEqual(r['count'], 16)
        self.assertEqual(r['limiting'], ['Bitter Campari'])
        self.assertEqual(r['complete_dosed'], 0)
        self.assertEqual(r['rows'][0]['remaining'], '220.0')
        self.assertEqual(r['rows'][2]['missing'], '480')

    def test_exact_decimal_boundary_zero_and_manual_dose(self):
        r = calculate(dict(recipe_id='spritz', mode='stock', ingredients={
            'prosecco':dict(stock='0.27', unit='l'),
            'soda':dict(dose='30', stock='90', unit='ml')}))
        self.assertEqual(r['count'], 3)
        self.assertNotIn('Soda (uno spruzzo)', r['unquantified'])
        zero = calculate(dict(recipe_id='negroni', mode='stock', ingredients={'gin':dict(stock=0)}))
        self.assertEqual(zero['count'], 0)
        self.assertEqual(zero['rows'][0]['missing'], '0')

    def test_all_available_complete(self):
        items = {i['id']:dict(stock=10000, dose=100 if i['amount'] is None else i['amount'])
                 for i in recipes()[0]['ingredients']}
        r = calculate(dict(recipe_id='negroni', mode='stock', ingredients=items))
        self.assertEqual(r['count'], 100)
        self.assertEqual(r['complete_dosed'], 100)
        self.assertEqual(r['unquantified'], [])
        self.assertTrue(all(row['missing'] == '0' for row in r['rows']))

    def test_invalid_requests(self):
        bad = [None, [], {}, dict(recipe_id='missing',mode='stock'),
               dict(recipe_id='negroni',mode='stock'),
               *[dict(recipe_id='negroni', mode='target',count=v) for v in [True,0,-1,'NaN','Infinity','1.2',100001]],
               *[dict(recipe_id='negroni',mode='stock',ingredients=i) for i in [[],{'nope':{}}, {'gin':None},
                  {'gin':dict(stock=-1)}, {'gin':dict(stock=1,unit='kg')}, {'ice':dict(stock=1)},
                  {'ice':dict(dose=0,stock=1)}]]]
        for data in bad:
            with self.subTest(data=data), self.assertRaises(ValueError):
                calculate(data)


class CocktailAccess(unittest.TestCase):
    def setUp(self):
        from tests import test_warehouse_price_filters as fixtures
        from routes.cocktails import cocktails_bp
        from extensions import db
        from models import Role, AppPreference
        fixtures.WarehousePriceFilterTests.setUp(self)
        db.metadata.create_all(db.engine,tables=[AppPreference.__table__])
        self.client.application.register_blueprint(cocktails_bp, url_prefix='/developer/cocktails')
        db.session.add(Role(name='dev', weight=500)); db.session.commit()

    def tearDown(self):
        from tests import test_warehouse_price_filters as fixtures
        fixtures.WarehousePriceFilterTests.tearDown(self)

    def test_same_guard_for_page_api_and_no_store(self):
        from unittest.mock import patch
        from extensions import db
        from models import Role, FunctionAccessPolicy
        db.session.add(FunctionAccessPolicy(function_key='cocktails.calculation', label='Cocktails',
                       mode='minimum', minimum_role_id=Role.query.filter_by(name='staff').one().id))
        db.session.commit()
        payload = dict(recipe_id='negroni',mode='target',count=10)
        self.assertEqual(self.client.post('/developer/cocktails/calculate',json=payload).status_code,403)
        self.assertEqual(self.client.get('/developer/cocktails', headers={'Content-Type':'application/json'}).status_code,403)
        self.user.max_role_weight = 500
        with patch('routes.cocktails.render_template',return_value='draft'):
            self.assertEqual(self.client.get('/developer/cocktails').status_code,200)
        response = self.client.post('/developer/cocktails/calculate',json=payload)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.assertEqual(self.client.post('/developer/cocktails/calculate',json=[]).status_code,400)
        with self.client.session_transaction() as session: session.clear()
        self.user.is_authenticated = False
        self.assertNotEqual(self.client.post('/developer/cocktails/calculate',json=payload).status_code,200)

    def test_menu_migration_and_template(self):
        import importlib.util
        from pathlib import Path
        from alembic.migration import MigrationContext
        from alembic.operations import Operations
        from sqlalchemy import text
        from extensions import db
        from models import Menu, Role
        from jinja2 import Environment, FileSystemLoader, ChoiceLoader, DictLoader
        root = Path(__file__).parents[1]
        db.metadata.create_all(db.engine,tables=[Menu.__table__])
        path = root / 'migrations/versions/zl0a1b2c3d4e_cocktails_draft_menu.py'
        spec = importlib.util.spec_from_file_location('cocktail_menu',path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade(); module.upgrade()
                rows = conn.execute(text("SELECT * FROM menus WHERE route='/developer/cocktails'")).mappings().all()
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0]['minimum_role_id'],Role.query.filter_by(name='dev').one().id)
                self.assertEqual(rows[0]['name'],'Calcolo cocktail - bozza')
                module.downgrade(); module.upgrade()
        env = Environment(loader=ChoiceLoader([DictLoader({'base.html':'{% block content %}{% endblock %}{% block extra_js %}{% endblock %}'}),FileSystemLoader(root/'templates')]))
        page = env.get_template('functions/cocktails.html').render(recipes=recipes(),app_version='test',url_for=lambda endpoint,**kw:'/'+endpoint)
        self.assertIn('cocktail-data',page)
        self.assertIn('cocktails.calculation',page)
        self.assertIn('Negroni',page)
