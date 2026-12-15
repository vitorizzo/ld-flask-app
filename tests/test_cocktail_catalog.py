import json
import unittest
from unittest.mock import patch, MagicMock
from sqlalchemy.exc import SQLAlchemyError
from extensions import db
from models import AppPreference
from tools.cocktails import recipes, calculate
from tools.cocktail_catalog import measure, normalize, remote, CatalogError, download_recipe, image_url, recipe_photo
from tests import test_cocktails


DRINK = dict(idDrink='11000', strDrink='Test drink', strInstructions='Shake with ice.',
             strInstructionsIT='Agita con ghiaccio.', strIngredient1='Rum', strMeasure1='1 1/2 oz',
             strIngredient2='Lime juice', strMeasure2='2 cl', strIngredient3='Sugar', strMeasure3='a pinch')


class CatalogMeasures(unittest.TestCase):
    def test_photo_url_validation_and_normalization(self):
        url='https://www.thecocktaildb.com/images/media/drink/test123.jpg'
        self.assertEqual(normalize(dict(DRINK,strDrinkThumb=url))['image_url'],url)
        for value in [None,'http://www.thecocktaildb.com/images/media/drink/test.jpg','https://evil.test/image.jpg','javascript:alert(1)','https://www.thecocktaildb.com.evil.test/images/media/drink/test.jpg']:
            self.assertIsNone(image_url(value))
    def test_exact_conversions_and_unknowns(self):
        for raw, expected in [('1 1/2 oz',('44.360294','ml')),('½ oz',('14.786765','ml')),
                              ('0,5 l',('500','ml')),('1/2 kg',('500','g')),('2 tsp',('10','ml')),
                              ('6 leaves',('6','pz')),('1 tbsp',('15','ml'))]:
            self.assertEqual(measure(raw),expected,raw)
        for raw in ['a splash','1-2 oz','fill','1/0 ml','0 ml','9'*100+' ml','a pinch','']:
            self.assertEqual(measure(raw),(None,'ml'),raw)

    def test_preserve_original_and_language(self):
        r = normalize(DRINK)
        self.assertEqual(r['ingredients'][0]['source_measure'],'1 1/2 oz')
        self.assertEqual(r['ingredients'][2]['amount'],None)
        self.assertEqual(r['method'],'Agita con ghiaccio.')
        self.assertEqual(r['language'],'it')
        r = normalize(dict(DRINK,strInstructionsIT=None))
        self.assertEqual(r['language'],'en')
        for invalid in [None,{},dict(DRINK,idDrink='../../'),dict(DRINK,strIngredient1=None,strIngredient2=None,strIngredient3=None)]:
            with self.assertRaises(CatalogError): normalize(invalid)


class CatalogArchive(test_cocktails.CocktailAccess):
    # Inherit the isolated role/login fixture, without rerunning its test methods.
    test_menu_migration_and_template = None
    test_same_guard_for_page_api_and_no_store = None

    def setUp(self):
        super().setUp()
        self.user.max_role_weight = 500

    def test_photos_for_local_existing_and_new_recipes(self):
        url='https://www.thecocktaildb.com/images/media/drink/test123.jpg'
        with patch('tools.cocktail_catalog.remote',return_value=[dict(DRINK,strDrink='Negroni',strDrinkThumb=url)]):
            self.assertEqual(self.client.get('/developer/cocktails/photo?recipe_id=negroni').json['image_url'],url)
        with patch('tools.cocktail_catalog.remote',return_value=[dict(DRINK,strDrink='Wrong cocktail',strDrinkThumb=url)]):
            self.assertIsNone(recipe_photo('negroni'))
        with patch('tools.cocktail_catalog.remote',return_value=[dict(DRINK,strDrinkThumb=url)]):
            download_recipe('11000')
        with patch('tools.cocktail_catalog.remote') as provider:
            self.assertEqual(recipe_photo('tcdb-11000'),url);provider.assert_not_called()
        row=AppPreference.query.filter_by(key='cocktails.recipe.11000').one()
        old=dict(row.value_json);old.pop('image_url');row.value_json=old;db.session.commit()
        with patch('tools.cocktail_catalog.remote',return_value=[dict(DRINK,strDrinkThumb=url)]) as provider:
            self.assertEqual(recipe_photo('tcdb-11000'),url)
            provider.assert_called_once_with('lookup',{'i':'11000'})
        self.assertEqual(self.client.get('/developer/cocktails/photo?recipe_id=unknown').status_code,400)
        self.user.max_role_weight=40
        self.assertEqual(self.client.get('/developer/cocktails/photo?recipe_id=negroni',headers={'Content-Type':'application/json'}).status_code,403)

    def test_search_does_not_save_then_download_persists_and_calculates(self):
        with patch('tools.cocktail_catalog.remote',return_value=[DRINK]) as provider:
            response = self.client.get('/developer/cocktails/online?q=Test')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json['results'],[dict(provider_id='11000',name='Test drink')])
            self.assertEqual(AppPreference.query.count(),0)
            result = self.client.post('/developer/cocktails/download',json={'provider_id':'11000'})
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.headers['Cache-Control'],'no-store')
            self.assertEqual(AppPreference.query.count(),1)
            provider.assert_called_with('lookup',{'i':'11000'})
        db.session.remove()
        self.assertEqual(recipes()[-1]['id'],'tcdb-11000')
        result = calculate(dict(recipe_id='tcdb-11000',mode='target',count=2))
        self.assertEqual(result['rows'][0]['needed'],'88.720588')
        with patch('tools.cocktail_catalog.remote') as provider:
            download_recipe('11000'); provider.assert_not_called()
        result = calculate(dict(recipe_id='tcdb-11000',mode='stock',ingredients={
            'i3':dict(dose='1',dose_unit='g',stock='0.1',unit='kg')}))
        self.assertEqual(result['count'],100)
        self.assertEqual(result['rows'][2]['unit'],'g')

    def test_preserve_local_recipe_and_errors(self):
        with patch('tools.cocktail_catalog.remote',return_value=[dict(DRINK,strDrink='Negroni')]):
            self.assertEqual(download_recipe('11000')['id'],'negroni')
        self.assertEqual(AppPreference.query.count(),0)
        with patch('tools.cocktail_catalog.remote',side_effect=CatalogError('Servizio non disponibile')):
            self.assertEqual(self.client.get('/developer/cocktails/online?q=test').status_code,502)
            self.assertEqual(self.client.post('/developer/cocktails/download',json={'provider_id':'11000'}).status_code,502)
        for value in [None,[],{}, {'provider_id':'../bad'}]:
            self.assertEqual(self.client.post('/developer/cocktails/download',json=value).status_code,400)
        self.assertEqual(self.client.get('/developer/cocktails/online?q=a').status_code,400)
        with patch('tools.cocktail_catalog.remote',return_value=[]):
            self.assertEqual(self.client.get('/developer/cocktails/online?q=empty').json['results'],[])
            self.assertEqual(self.client.post('/developer/cocktails/download',json={'provider_id':'11000'}).status_code,400)

    def test_access_and_save_failure(self):
        self.user.max_role_weight = 40
        with patch('tools.cocktail_catalog.remote') as provider:
            self.assertEqual(self.client.get('/developer/cocktails/online?q=test',headers={'Content-Type':'application/json'}).status_code,403)
            self.assertEqual(self.client.post('/developer/cocktails/download',json={'provider_id':'11000'}).status_code,403)
            provider.assert_not_called()
        self.user.max_role_weight = 500
        with patch('tools.cocktail_catalog.remote',return_value=[DRINK]), patch.object(db.session,'commit',side_effect=SQLAlchemyError('private')):
            response = self.client.post('/developer/cocktails/download',json={'provider_id':'11000'})
        self.assertEqual(response.status_code,503)
        self.assertNotIn('private',response.text)
        self.assertEqual(AppPreference.query.count(),0)

    def test_http_timeout_size_and_malformed_response(self):
        import requests
        for payload in [dict(drinks=[DRINK]),dict(drinks=None)]:
            response = MagicMock(status_code=200)
            response.__enter__.return_value = response
            response.iter_content.return_value = [json.dumps(payload).encode()]
            with patch('tools.cocktail_catalog.requests.get',return_value=response) as get:
                self.assertEqual(remote('search',{'s':'test'}),payload['drinks'] or [])
                self.assertEqual(get.call_args.kwargs['timeout'],(3,10))
                self.assertFalse(get.call_args.kwargs['allow_redirects'])
        with patch('tools.cocktail_catalog.requests.get',side_effect=requests.Timeout('secret')):
            with self.assertRaisesRegex(CatalogError,'Impossibile'): remote('search',{})
        for chunks in [[b'bad'],[b'{}'],[b'x'*1048577]]:
            response = MagicMock(status_code=200);response.__enter__.return_value=response
            response.iter_content.return_value=chunks
            with patch('tools.cocktail_catalog.requests.get',return_value=response), self.assertRaises(CatalogError):
                remote('search',{})
