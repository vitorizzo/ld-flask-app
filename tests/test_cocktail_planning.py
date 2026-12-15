import copy
import unittest
from unittest.mock import patch
from extensions import db
from models import AppPreference, Articoli
from tools.cocktails import calculate, recipes
from tools.cocktail_catalog import preview_recipe, read_preview, download_recipe
from tools.cocktail_planning import defaults, save_defaults, save_plan, PlanConflict, delete_recipe
from tests import test_cocktails
from tests.test_cocktail_catalog import DRINK


def product(code, size, unit='ml', **changes):
    return dict(code=code,share='100',package_amount=str(size),package_unit=unit,price_source='costo',manual_price='',**changes)


class CocktailPlanning(test_cocktails.CocktailAccess):
    test_menu_migration_and_template=None
    test_same_guard_for_page_api_and_no_store=None

    def setUp(self):
        super().setUp();self.user.max_role_weight=500
        from models import Barcode
        from flask import session
        default=Barcode.__table__.c.id.server_default
        try:
            Barcode.__table__.c.id.server_default=None
            db.metadata.create_all(db.engine,tables=[Barcode.__table__])
        finally:
            Barcode.__table__.c.id.server_default=default
        self.request_context=self.client.application.test_request_context()
        self.request_context.push();session['_user_id']='1'

    def tearDown(self):
        self.request_context.pop();super().tearDown()

    def ingredients(self):
        result={
            'gin':{'products':[product('A',700)]},
            'campari':{'products':[product('B',1000)]},
            'vermouth':{'products':[product('C',1000)]},
            'orange':{'products':[product('D',10,'pz')]},
            'ice':{'dose':'150','dose_unit':'g','products':[dict(code='E',share='100',package_amount='1',package_unit='kg',price_source='manual',manual_price='2')]},
        }
        return result

    def test_consumption_unit_cost_and_whole_package_spend(self):
        r=calculate(dict(recipe_id='negroni',mode='target',count=10,ingredients=self.ingredients()))
        self.assertTrue(r['cost_complete'])
        self.assertEqual((r['cocktail_cost'],r['consumption_cost'],r['purchase_cost']),('1.00','9.99','22.00'))
        self.assertEqual(next(p['packages'] for p in r['shopping'] if p['code']=='E'),2)
        self.assertEqual(db.session.get(Articoli,'A').costo,3)

    def test_stock_reduces_purchase_but_not_consumption(self):
        entries=self.ingredients();entries['gin'].update(stock='700',unit='ml')
        r=calculate(dict(recipe_id='negroni',mode='target',count=10,ingredients=entries))
        self.assertEqual(r['purchase_cost'],'19.00');self.assertEqual(r['consumption_cost'],'9.99')
        r=calculate(dict(recipe_id='negroni',mode='stock',ingredients={'gin':{'stock':'0','products':[product('A',700)]}}))
        self.assertEqual(r['count'],0)
        self.assertEqual(r['known_consumption_cost'],'0.00')

    def test_multi_products_and_aggregate_same_article_before_rounding(self):
        entries=self.ingredients()
        entries['gin']['products']=[dict(product('A',700),share='50'),dict(product('B',1000),share='50')]
        entries['campari']['products']=[product('A',70,'cl')]
        r=calculate(dict(recipe_id='negroni',mode='target',count=10,ingredients=entries))
        a=next(p for p in r['shopping'] if p['code']=='A')
        self.assertEqual(a['needed'],'450.0');self.assertEqual(a['packages'],1)
        entries['gin']['products'][1]['share']='20'
        with self.assertRaisesRegex(ValueError,'100%'):
            calculate(dict(recipe_id='negroni',mode='target',count=10,ingredients=entries))

    def test_missing_data_is_not_zero_cost(self):
        entries=self.ingredients();entries['gin']['products'][0]['package_amount']=''
        entries['ice']['products'][0]['manual_price']=''
        r=calculate(dict(recipe_id='negroni',mode='target',count=10,ingredients=entries))
        self.assertFalse(r['cost_complete']);self.assertIsNone(r['cocktail_cost']);self.assertTrue(r['cost_issues'])
        self.assertIsNone(next(p['packages'] for p in r['shopping'] if p['code']=='A'))
        entries=self.ingredients();entries['ice']['products'][0]['manual_price']='0'
        self.assertTrue(calculate(dict(recipe_id='negroni',mode='target',count=10,ingredients=entries))['cost_complete'])

    def test_bad_products_formats_and_prices_are_rejected(self):
        for change in [dict(code='missing'),dict(package_unit='kg'),dict(package_amount='-1'),dict(share='0'),dict(price_source='secret'),dict(manual_price='NaN'),dict(package_unit=[])]:
            entries=self.ingredients();entries['gin']['products'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                calculate(dict(recipe_id='negroni',mode='target',count=1,ingredients=entries))
        entries=self.ingredients();entries['campari']['products']=[product('A',500)]
        with self.assertRaisesRegex(ValueError,'incoerenti'):
            calculate(dict(recipe_id='negroni',mode='target',count=1,ingredients=entries))

    def test_defaults_revision_empty_and_additional_ice(self):
        base=defaults()
        base['rules'][0]['amount']='120';base['rules'][1]['amount']='30';base['add_ice']=True
        updated=save_defaults(base);self.assertEqual(updated['revision'],1)
        r=calculate(dict(recipe_id='spritz',mode='target',count=2))
        self.assertEqual(next(row['needed'] for row in r['rows'] if row['id']=='ice'),'240')
        r=calculate(dict(recipe_id='margarita',mode='target',count=2,ingredients={'ice':{'dose':'50','dose_unit':'g'}}))
        self.assertEqual(next(row['needed'] for row in r['rows'] if row['id']=='ice'),'100')
        with self.assertRaises(PlanConflict):save_defaults(base)
        bad=copy.deepcopy(updated);bad['rules'][0]['amount']='-10'
        with self.assertRaises(ValueError):save_defaults(bad)
        self.assertEqual(defaults()['rules'][0]['amount'],'120')

    def test_plans_persist_and_conflicts_do_not_overwrite(self):
        data=dict(recipe_id='negroni',ingredients=self.ingredients(),revision=0)
        saved=save_plan(data);self.assertEqual(saved['revision'],1)
        self.assertEqual(saved['ingredients']['gin']['products'][0]['code'],'A')
        with self.assertRaises(PlanConflict):save_plan(data)
        self.assertEqual(AppPreference.query.filter_by(key='cocktails.plan.negroni').count(),1)

    def test_preview_calculation_without_archive_and_explicit_save(self):
        with patch('tools.cocktail_catalog.remote',return_value=[DRINK]):
            preview=preview_recipe('11000')
        self.assertEqual(AppPreference.query.count(),0)
        r=calculate(dict(recipe_id='tcdb-11000',preview_token=preview['preview_token'],mode='target',count=2))
        self.assertEqual(r['rows'][0]['needed'],'88.720588')
        self.assertEqual(AppPreference.query.count(),0)
        with self.assertRaises(ValueError):read_preview(preview['preview_token']+'bad')
        with patch('tools.cocktail_catalog.remote') as remote:
            saved=download_recipe('11000',preview['preview_token']);remote.assert_not_called()
        self.assertEqual(saved['id'],'tcdb-11000');self.assertEqual(AppPreference.query.count(),1)
        delete_recipe('tcdb-11000');self.assertEqual(AppPreference.query.count(),0)

    def test_seed_deletion_survives_reload_and_removes_plan(self):
        save_plan(dict(recipe_id='negroni',ingredients=self.ingredients(),revision=0))
        delete_recipe('negroni');db.session.remove()
        self.assertNotIn('negroni',{r['id'] for r in recipes()})
        self.assertIsNone(AppPreference.query.filter_by(key='cocktails.plan.negroni').first())
        with self.assertRaises(ValueError):calculate(dict(recipe_id='negroni',mode='target',count=1))
        self.assertEqual(len(recipes()),3)

    def test_new_endpoints_access_search_and_preview(self):
        response=self.client.get('/developer/cocktails/products?q=Caffe&basis=costo')
        self.assertEqual(response.status_code,200);self.assertEqual(response.json['products'][0]['price'],'3.0000')
        with patch('tools.cocktail_catalog.remote',return_value=[DRINK]):
            response=self.client.get('/developer/cocktails/preview?provider_id=11000')
        self.assertEqual(response.status_code,200);self.assertEqual(AppPreference.query.count(),0)
        self.assertEqual(self.client.post('/developer/cocktails/defaults',json={}).status_code,400)
        self.user.max_role_weight=40
        for path,method in [('/preview?provider_id=11000','get'),('/products?q=Gin','get'),('/defaults','get'),('/defaults','post'),('/plan','post'),('/recipes/negroni','delete')]:
            r=getattr(self.client,method)('/developer/cocktails'+path,headers={'Content-Type':'application/json'})
            self.assertEqual(r.status_code,403,path)

    def test_explicit_preview_can_save_distinct_recipe_with_same_name(self):
        with patch('tools.cocktail_catalog.remote',return_value=[dict(DRINK,strDrink='Negroni')]):
            preview=preview_recipe('11000')
        download_recipe('11000',preview['preview_token'])
        self.assertEqual({r['id'] for r in recipes() if r['name']=='Negroni'},{'negroni','tcdb-11000'})
        delete_recipe('tcdb-11000')
        self.assertIn('negroni',{r['id'] for r in recipes()})

    def test_unchanged_default_follows_updates_but_manual_override_wins(self):
        setting=defaults();setting['rules'][0]['amount']='120';setting=save_defaults(setting)
        entries=self.ingredients();entries['ice']['dose']='120'
        plan=save_plan(dict(recipe_id='negroni',ingredients=entries,revision=0))
        self.assertEqual(plan['ingredients']['ice']['dose'],'')
        setting['rules'][0]['amount']='180';save_defaults(setting)
        from tools.cocktail_planning import prepared_recipe
        self.assertEqual(next(i['amount'] for i in prepared_recipe({'recipe_id':'negroni'})['ingredients'] if i['id']=='ice'),'180')
        plan['ingredients']['ice']['dose']='90'
        save_plan(dict(recipe_id='negroni',ingredients=plan['ingredients'],revision=plan['revision']))
        row=AppPreference.query.filter_by(key='cocktails.plan.negroni').one()
        self.assertEqual(row.value_json['ingredients']['ice']['dose'],'90')

    def test_preview_expiry_and_transaction_rollback(self):
        with patch('tools.cocktail_catalog.remote',return_value=[DRINK]),patch('itsdangerous.timed.TimestampSigner.get_timestamp',return_value=1):
            preview=preview_recipe('11000')
        with self.assertRaisesRegex(ValueError,'scaduta'):
            read_preview(preview['preview_token'])
        from sqlalchemy.exc import SQLAlchemyError
        with patch.object(db.session,'commit',side_effect=SQLAlchemyError('private')):
            response=self.client.post('/developer/cocktails/defaults',json=defaults())
        self.assertEqual(response.status_code,503)
        self.assertEqual(AppPreference.query.count(),0)
        response=self.client.post('/developer/cocktails/defaults',json=defaults())
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.post('/developer/cocktails/defaults',json=dict(defaults(),revision=0)).status_code,409)
