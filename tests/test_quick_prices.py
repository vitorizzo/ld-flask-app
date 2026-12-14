"""Developer trial: authorization, real prices and barcode associations."""
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from jinja2 import Environment, FileSystemLoader, DictLoader, ChoiceLoader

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

    def test_barcode_expands_family_from_base_and_year_with_canonical_priority(self):
        db.session.execute(Articoli.__table__.insert(), [
            dict(id_art=201,cod_art='VINO',descrizione='Vino base',prezzo_3=11),
            dict(id_art=202,cod_art='VINO-21',descrizione='Vino 2021',prezzo_3=12),
            dict(id_art=203,cod_art='VINO-24',descrizione='Vino 2024',prezzo_3=15),
            dict(id_art=204,cod_art='ALTRO-24',descrizione='Altra famiglia 800001',prezzo_3=99),
        ])
        db.session.execute(Barcode.__table__.insert(), [
            dict(id=1,cod_bar='800001',cod_art='ALTRO-24',id_art=202),
            dict(id=2,cod_bar='800002',cod_art='VINO',id_art=None),
            dict(id=3,cod_bar='800001',cod_art='VINO-24',id_art=None),
        ]);db.session.commit()
        for code in ('800001','800002'):
            result = self.get(q=code).json
            self.assertTrue(result['barcode_search'])
            self.assertEqual({p['code'] for p in result['products']},{'VINO','VINO-21','VINO-24'})
            self.assertEqual(next(p['price'] for p in result['products'] if p['code']=='VINO-24'),'€. 15,000')
        self.assertFalse(self.get(q='Vino').json['barcode_search'])

    def test_barcode_family_escapes_wildcards_and_paginates_all_years(self):
        db.session.execute(Articoli.__table__.insert(), [
            dict(id_art=300+i,cod_art=f'V_%-{i:02}',descrizione=f'Annata {i:02}',prezzo_3=i)
            for i in range(25)] + [dict(id_art=400,cod_art='V_AB-24',descrizione='Estraneo',prezzo_3=99)])
        db.session.execute(Barcode.__table__.insert().values(id=1,cod_bar='800003',cod_art='V_%-00',id_art=None))
        db.session.commit()
        first=self.get(q='800003').json;second=self.get(q='800003',page=2).json
        self.assertEqual(len(first['products']),20);self.assertTrue(first['has_more'])
        self.assertEqual(len(second['products']),5);self.assertFalse(second['has_more'])
        self.assertEqual(len({p['code'] for p in first['products']+second['products']}),25)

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
        with patch('tools.quick_prices.render_template', return_value='trial') as render:
            response = self.client.get('/developer/prezzi-rapidi')
        render.assert_called_once_with('search/quick_prices.html', trial=True)
        self.assertEqual(response.headers['Cache-Control'],'no-store')

    def test_operational_staff_agent_and_customer_access(self):
        def public():
            return self.client.get('/search/prezzi-rapidi/dati?q=Caffe', headers={'Content-Type':'application/json'})
        self.user.max_role_weight=40
        self.user.active_roles=[Role.query.filter_by(name='staff').one()]
        self.assertEqual(public().status_code,200)
        self.user.max_role_weight=30
        self.user.active_roles=[Role.query.filter_by(name='agente').one()]
        self.user.has_active_role=lambda *roles: 'agente' in roles
        self.user.listino_prezzo='costo'
        response=public()
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['price_list'],'prezzo3')
        self.user.max_role_weight=20
        self.user.active_roles=[SimpleNamespace(id=20,name='customer',weight=20)]
        self.user.has_active_role=lambda *roles: 'customer' in roles
        self.assertEqual(public().status_code,403)
        for path in ['/search/prezzi-rapidi','/search/prezzi-rapidi/collegamento.url']:
            self.assertEqual(self.client.get(path,headers={'Content-Type':'application/json'}).status_code,403)

    def test_public_page_and_windows_shortcut_use_canonical_url(self):
        with patch('tools.quick_prices.render_template',return_value='prices') as render:
            response=self.client.get('/search/prezzi-rapidi')
        render.assert_called_once_with('search/quick_prices.html',trial=False)
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        response=self.client.get('/search/prezzi-rapidi/collegamento.url',base_url='https://ldapp.example')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data,b'[InternetShortcut]\r\nURL=https://ldapp.example/search/prezzi-rapidi\r\n')
        self.assertIn('Prezzi LD.url',response.headers['Content-Disposition'])
        self.assertEqual(response.headers['Cache-Control'],'no-store')

    def test_login_redirect_retains_direct_destination(self):
        app=self.client.application
        app.add_url_rule('/login',endpoint='auth.login',view_func=lambda:'login')
        app.login_manager.login_view='auth.login'
        with self.client.session_transaction() as session: session.clear()
        response=self.client.get('/search/prezzi-rapidi')
        self.assertEqual(response.status_code,302)
        self.assertIn('next=%2Fsearch%2Fprezzi-rapidi',response.headers['Location'])

    def test_manifest_and_home_destinations(self):
        root=Path(__file__).parents[1]
        main=json.loads((root/'static/manifest.json').read_text(encoding='utf8'))
        prices=json.loads((root/'static/quick-prices-manifest.json').read_text(encoding='utf8'))
        self.assertEqual((main['id'],main['start_url'],main['scope']),('/','/','/'))
        self.assertEqual(prices['start_url'],'/search/prezzi-rapidi')
        self.assertNotEqual(prices['id'],main['id'])
        self.assertTrue(prices['start_url'].startswith(prices['scope']))
        self.assertEqual(main['shortcuts'][0]['url'],prices['start_url'])
        stubs={'base.html':'{% block content %}{% endblock %}',**{name:'' for name in ['partials/install_banner.html','partials/home_tutorial_dialog.html','partials/manual_order_modal.html']}}
        env=Environment(loader=ChoiceLoader([DictLoader(stubs),FileSystemLoader(root/'templates')]))
        template=env.get_template('home.html')
        for weight,role,expected in [(40,'staff',True),(30,'agente',True),(20,'customer',False),(0,'visitor',False)]:
            user=SimpleNamespace(is_authenticated=weight>0,max_role_weight=weight,active_roles=[],has_active_role=lambda *names:role in names)
            page=template.render(current_user=user,role_weight=lambda name:{'staff':40,'office':40,'dev':500,'customer':20}[name],url_for=lambda endpoint,**kw:'/'+endpoint,request=SimpleNamespace(endpoint='home',args={}))
            self.assertEqual('href="/search.quick_prices"' in page,expected,role)

    def test_operational_template_uses_only_dedicated_manifest(self):
        root=Path(__file__).parents[1]
        env=Environment(loader=ChoiceLoader([
            DictLoader({'base.html':'{% block manifest %}<link rel="manifest" href="main-manifest">{% endblock %}{% block content %}{% endblock %}{% block extra_js %}{% endblock %}'}),
            FileSystemLoader(root/'templates')]))
        template=env.get_template('search/quick_prices.html')
        link=lambda endpoint,filename=None,**kw:'/static/'+filename if filename else '/'+endpoint
        live=template.render(trial=False,url_for=link,app_version='test')
        self.assertIn('quick-prices-manifest.json',live)
        self.assertEqual(live.count('rel="manifest"'),1)
        self.assertIn('data-url="/search.quick_prices_data"',live)
        self.assertIn('Collegamento Windows',live)
        self.assertIn('iPhone',live)
        trial=template.render(trial=True,url_for=link,app_version='test')
        self.assertIn('main-manifest',trial)
        self.assertNotIn('quick-prices-manifest.json',trial)
        self.assertNotIn('data-price-install>',trial)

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
