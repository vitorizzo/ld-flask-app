import importlib.util
import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from extensions import db
from models import (Articoli, Role, Menu, ProductLabel, ProductLabelArticle, LabelPrintItem,
                    LabelCatalogCompany, LabelCatalogKeyword, LabelArchive, Barcode, User, FunctionAccessPolicy)
from routes.product_labels import labels_bp
from tools.product_labels import base_code, clean_label, normalize, classify
from tests import test_warehouse_price_filters as fixtures


class ProductLabelTests(unittest.TestCase):
    def setUp(self):
        fixtures.WarehousePriceFilterTests.setUp(self)
        self.client.application.register_blueprint(labels_bp,url_prefix='/developer/etichette')
        db.metadata.create_all(db.engine,tables=[Menu.__table__,ProductLabel.__table__,ProductLabelArticle.__table__,LabelPrintItem.__table__,LabelCatalogCompany.__table__,LabelCatalogKeyword.__table__,LabelArchive.__table__])
        default = Barcode.__table__.c.id.server_default
        try:
            Barcode.__table__.c.id.server_default = None
            db.metadata.create_all(db.engine, tables=[Barcode.__table__, User.__table__])
        finally:
            Barcode.__table__.c.id.server_default = default
        db.session.add(Role(id=500,name='dev',weight=500));db.session.commit()
        self.user.max_role_weight=500
        self.user.active_roles=[Role.query.filter_by(name='dev').one()]
        db.session.execute(Articoli.__table__.insert(),[
            dict(id_art=101,cod_art='WINE-19',descrizione='Vino Lampato',prezzo_3=10),
            dict(id_art=102,cod_art='WINE-24',descrizione='Vino Lampato nuovo',prezzo_3=None),
        ]);db.session.commit()

    tearDown=fixtures.WarehousePriceFilterTests.tearDown

    def get(self,path):
        return self.client.get('/developer/etichette'+path,headers={'Content-Type':'application/json'})

    def post(self,path,data):
        return self.client.post('/developer/etichette'+path,json=data)

    def data(self,**changes):
        return dict(article_code='WINE-19',riga_1='Vino Lampato',riga_2='Riserva',riga_3='Azienda',riga_4='75cl',prezzo='14,90',copies='2',revision=0,layout='auto',**changes)

    def test_base_code_is_only_final_two_digit_suffix(self):
        for code,base in [('ABC-19','ABC'),('ABC-20','ABC'),('A-B-24','A-B'),('ABC-2024','ABC-2024'),('ABC-XYZ','ABC-XYZ'),('ABC','ABC')]:
            self.assertEqual(base_code(code),base)

    def test_quick_label_always_proposes_selected_article_price3(self):
        from tools.quick_price_labels import quick_label_data
        self.assertEqual(Decimal(quick_label_data('WINE-19')['label']['prezzo']), Decimal('10'))
        response = self.post('/api/queue', self.data())
        self.assertEqual(response.status_code, 200)
        result = quick_label_data('WINE-19')
        self.assertEqual(Decimal(result['label']['prezzo']), Decimal('10'))
        self.assertEqual(result['label']['riga_2'], 'Riserva')
        self.assertTrue(result['has_saved_label'])
        self.assertEqual(quick_label_data('WINE-24')['label']['prezzo'], '')
        db.session.execute(Articoli.__table__.update().where(Articoli.cod_art == 'WINE-24').values(prezzo_3=0))
        db.session.commit()
        self.assertEqual(Decimal(quick_label_data('WINE-24')['label']['prezzo']), Decimal('0'))

    def test_save_link_family_reuse_price_and_stale_update(self):
        self.assertIsNone(self.get('/api/article/WINE-19').json['label'])
        response=self.post('/api/queue',self.data());self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(ProductLabel.query.count(),1)
        self.assertEqual(ProductLabelArticle.query.one().article_code,'WINE-19')
        next_article=self.get('/api/article/WINE-24').json
        self.assertEqual(next_article['label']['prezzo'],'14.9000')
        self.assertEqual(next_article['article']['current_price'],'')
        data=self.data();data.update(article_code='WINE-24',revision=1,prezzo='16.90')
        self.assertEqual(self.post('/api/queue',data).status_code,200)
        self.assertEqual(ProductLabel.query.count(),1)
        self.assertEqual(ProductLabelArticle.query.count(),2)
        self.assertEqual(ProductLabel.query.one().revision,2)
        self.assertEqual(LabelPrintItem.query.order_by(LabelPrintItem.id).first().prezzo,Decimal('14.9000'))
        self.assertEqual(self.post('/api/queue',data).status_code,409)
        self.assertEqual(LabelPrintItem.query.count(),2)

    def test_invalid_price_copies_layout_rollback(self):
        for key,value in [('copies','0'),('copies','1.5'),('copies',1000),('copies',True),('prezzo',''),('prezzo','NaN'),('prezzo','-1'),('prezzo','100000000'),('riga_1','a\nb'),('layout','unknown')]:
            data=self.data();data[key]=value
            response=self.post('/api/queue',data)
            self.assertEqual(response.status_code,400,(key,value,response.json))
            self.assertEqual(ProductLabel.query.count(),0)
            self.assertEqual(LabelPrintItem.query.count(),0)
        data=self.data();data['prezzo']='0'
        self.assertEqual(self.post('/api/queue',data).status_code,200)
        self.assertEqual(LabelPrintItem.query.one().prezzo,0)

    def test_catalog_keywords_company_activation_and_layout_snapshot(self):
        company=self.post('/api/catalog',dict(kind='company',value='Azienda LD')).json['companies'][0]
        response=self.post('/api/catalog',dict(kind='keyword',value='Làmpato',company_id=company['id']))
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.post('/api/classify',dict(riga_1='VINO LAMPATO')).json['layout'],'catalogo')
        self.assertEqual(self.post('/api/queue',self.data()).json['layout'],'catalogo')
        self.client.patch('/developer/etichette/api/catalog/company/'+str(company['id']),json=dict(active=False))
        self.assertEqual(self.post('/api/classify',dict(riga_1='Vino Lampato')).json['layout'],'normale')
        self.assertEqual(LabelPrintItem.query.one().layout,'catalogo')
        # Match only lines 1-3 as in the actual supplied Excel.
        self.assertEqual(self.post('/api/classify',dict(riga_4='Lampato')).json['layout'],'normale')

    def test_company_names_classify_without_keywords_and_manual_layout_is_preserved(self):
        company = self.post('/api/catalog', dict(kind='company', value='Cantina F\u00e0bbri')).json['companies'][0]
        response = self.post('/api/classify', dict(riga_3='Vino CANTINA FABBRI riserva'))
        self.assertEqual(response.json['layout'], 'catalogo')
        self.assertEqual(response.json['matches'], ['Cantina F\u00e0bbri'])
        self.assertEqual(self.post('/api/classify', dict(riga_4='Cantina Fabbri')).json['layout'], 'normale')
        data = self.data(); data.update(riga_3='Cantina Fabbri', layout='normale')
        result = self.post('/api/queue', data).json
        self.assertEqual(result['layout'], 'normale')
        self.assertEqual(result['automatic_layout'], 'catalogo')
        self.assertEqual(LabelPrintItem.query.one().layout, 'normale')
        self.client.patch('/developer/etichette/api/catalog/company/' + str(company['id']), json=dict(active=False))
        self.assertEqual(self.post('/api/classify', dict(riga_3='Cantina Fabbri')).json['layout'], 'normale')

    def test_company_keyword_deduplication_and_automatic_queue_snapshot(self):
        company = self.post('/api/catalog', dict(kind='company', value='Fabbri')).json['companies'][0]
        self.post('/api/catalog', dict(kind='keyword', value='Fabbri', company_id=company['id']))
        self.assertEqual(self.post('/api/classify', dict(riga_1='Vino Fabbri')).json['matches'], ['Fabbri'])
        data = self.data(); data.update(riga_3='Fabbri')
        result = self.post('/api/queue', data).json
        self.assertEqual(result['layout'], 'catalogo')
        self.assertEqual(LabelPrintItem.query.one().layout, 'catalogo')
        self.assertEqual(self.post('/api/classify', dict(riga_1='Nessuna corrispondenza')).json['layout'], 'normale')

    def test_catalog_edit_delete_and_company_associations(self):
        company = self.post('/api/catalog', dict(kind='company', value='Fabbri')).json['companies'][0]
        result = self.post('/api/catalog', dict(kind='keyword', value='Marchio', company_id=company['id'])).json
        keyword = result['keywords'][0]
        data = self.data(); data.update(riga_3='Fabbri')
        self.post('/api/queue', data)
        company_path = '/developer/etichette/api/catalog/company/' + str(company['id'])
        keyword_path = '/developer/etichette/api/catalog/keyword/' + str(keyword['id'])
        self.assertEqual(self.client.patch(company_path, json=dict(value='Fabbri aggiornata')).status_code, 200)
        self.assertEqual(LabelCatalogCompany.query.count(), 1)
        self.assertEqual(LabelCatalogKeyword.query.one().company_id, company['id'])
        self.assertEqual(self.client.patch(keyword_path, json=dict(value='Nuovo M\u00e0rchio', company_id=None)).status_code, 200)
        self.assertEqual(LabelCatalogKeyword.query.one().normalized, 'nuovo marchio')
        self.assertIsNone(LabelCatalogKeyword.query.one().company_id)
        self.assertEqual(self.client.delete(company_path).status_code, 200)
        self.assertEqual(self.client.delete(keyword_path).status_code, 200)
        self.assertEqual(LabelCatalogCompany.query.count(), 0)
        self.assertEqual(LabelCatalogKeyword.query.count(), 0)
        self.assertEqual(LabelPrintItem.query.one().layout, 'catalogo', 'Existing snapshots must be preserved')

    def test_catalog_edit_inactive_duplicates_validation_and_permission(self):
        first = self.post('/api/catalog', dict(kind='company', value='Prima')).json['companies'][0]
        second = self.post('/api/catalog', dict(kind='company', value='Seconda')).json['companies'][-1]
        keyword = self.post('/api/catalog', dict(kind='keyword', value='Marchio', company_id=first['id'])).json['keywords'][0]
        other = self.post('/api/catalog', dict(kind='keyword', value='Altro')).json['keywords'][0]
        base = '/developer/etichette/api/catalog/'
        for company in (first, second):
            self.client.patch(base+'company/'+str(company['id']), json=dict(active=False))
        path = base+'keyword/'+str(keyword['id'])
        self.client.patch(path, json=dict(active=False))
        self.assertEqual(self.client.patch(path, json=dict(value='Rinominato', company_id=first['id'])).status_code, 200)
        self.assertFalse(db.session.get(LabelCatalogKeyword, keyword['id']).is_active)
        self.assertEqual(self.client.patch(path, json=dict(value='Non salvare', company_id=second['id'])).status_code, 400)
        self.assertEqual(db.session.get(LabelCatalogKeyword, keyword['id']).keyword, 'Rinominato')
        self.assertEqual(self.client.patch(path, json=dict(value='Altro')).status_code, 409)
        self.assertEqual(self.client.patch(base+'company/'+str(first['id']), json=dict(value='Seconda')).status_code, 409)
        self.assertEqual(self.client.patch(path, json=dict(value='')).status_code, 400)
        self.user.max_role_weight = 20
        self.user.active_roles = [SimpleNamespace(id=20, name='customer', weight=20)]
        self.assertEqual(self.client.delete(path, headers={'Content-Type':'application/json'}).status_code, 403)
        self.assertEqual(self.client.patch(path, json=dict(value='Vietato')).status_code, 403)

    def test_company_deactivation_cascades_only_to_its_keywords(self):
        company = self.post('/api/catalog', dict(kind='company', value='Azienda')).json['companies'][0]
        db.session.add_all([
            LabelCatalogKeyword(keyword='Collegata', normalized='collegata', company_id=company['id']),
            LabelCatalogKeyword(keyword='Gia spenta', normalized='gia spenta', company_id=company['id'], is_active=False),
            LabelCatalogKeyword(keyword='Autonoma', normalized='autonoma', company_id=None),
        ])
        db.session.commit()
        self.post('/api/queue', self.data())
        path = '/developer/etichette/api/catalog/company/' + str(company['id'])
        response = self.client.patch(path, json=dict(active=False))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['affected_keywords'], 1)
        self.assertTrue(all(not row.is_active for row in LabelCatalogKeyword.query.filter_by(company_id=company['id'])))
        self.assertTrue(LabelCatalogKeyword.query.filter_by(keyword='Autonoma').one().is_active)
        self.assertEqual(LabelPrintItem.query.one().layout, 'catalogo')
        self.client.patch(path, json=dict(active=True))
        self.assertFalse(LabelCatalogKeyword.query.filter_by(keyword='Collegata').one().is_active)

    def test_company_delete_cascades_atomically_and_preserves_unrelated_data(self):
        from sqlalchemy.exc import IntegrityError
        company = self.post('/api/catalog', dict(kind='company', value='Azienda')).json['companies'][0]
        db.session.add_all([
            LabelCatalogKeyword(keyword='Collegata', normalized='collegata', company_id=company['id']),
            LabelCatalogKeyword(keyword='Spenta', normalized='spenta', company_id=company['id'], is_active=False),
            LabelCatalogKeyword(keyword='Autonoma', normalized='autonoma', company_id=None),
        ])
        db.session.commit()
        self.post('/api/queue', self.data())
        path = '/developer/etichette/api/catalog/company/' + str(company['id'])
        with patch.object(db.session, 'commit', side_effect=IntegrityError('test', {}, Exception('test'))):
            self.assertEqual(self.client.delete(path).status_code, 409)
        self.assertEqual(LabelCatalogKeyword.query.filter_by(company_id=company['id']).count(), 2)
        self.assertIsNotNone(db.session.get(LabelCatalogCompany, company['id']))
        result = self.client.delete(path)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json['affected_keywords'], 2)
        self.assertEqual(LabelCatalogKeyword.query.count(), 1)
        self.assertEqual(LabelCatalogKeyword.query.one().keyword, 'Autonoma')
        self.assertEqual(ProductLabel.query.count(), 1)
        self.assertEqual(LabelPrintItem.query.one().layout, 'catalogo')

    def test_archive_suggestions_are_not_automatically_linked(self):
        db.session.add(LabelArchive(source_row=2,riga_1='Vino Lampato',riga_2='',riga_3='',riga_4='75cl',prezzo=None));db.session.commit()
        response=self.get('/api/archive?q=Lampato')
        self.assertEqual(len(response.json['rows']),1)
        self.assertEqual(response.json['rows'][0]['prezzo'],'')
        self.assertIsNone(self.get('/api/article/WINE-19').json['label'])

    def test_private_queue_edit_delete_and_authorization(self):
        self.post('/api/queue',self.data())
        row=self.get('/api/queue').json['rows'][0]
        self.user.id=2
        self.assertEqual(self.get('/api/queue').json['rows'],[])
        self.assertEqual(self.get('/export/normale.xls').status_code,404)
        self.assertEqual(self.client.patch('/developer/etichette/api/queue/'+str(row['id']),json=dict(copies=5,revision=1)).status_code,404)
        self.user.id=1
        path='/developer/etichette/api/queue/'+str(row['id'])
        self.assertEqual(self.client.patch(path,json=dict(copies=5,revision=1)).status_code,200)
        self.assertEqual(self.client.delete(path,json=dict(revision=1)).status_code,409)
        self.assertEqual(self.client.delete(path,json=dict(revision=2)).status_code,200)
        self.assertEqual(ProductLabel.query.count(),1)
        self.user.max_role_weight=20;self.user.active_roles=[SimpleNamespace(id=20,name='customer',weight=20)]
        self.assertEqual(self.get('/api/queue').status_code,403)
        self.assertEqual(self.post('/api/queue',self.data()).status_code,403)
        self.assertEqual(self.get('/export/normale.xls').status_code,404)

    def test_legacy_downloads_removed_and_native_page(self):
        self.assertEqual(self.get('/export/normale.xls').status_code, 404)
        self.assertEqual(self.get('/template/catalogo.lbx').status_code, 404)
        from jinja2 import Environment, DictLoader, FileSystemLoader, ChoiceLoader
        env = Environment(loader=ChoiceLoader([
            DictLoader({'base.html': '{% block title %}{% endblock %}{% block extra_css %}{% endblock %}{% block content %}{% endblock %}{% block extra_js %}{% endblock %}'}),
            FileSystemLoader(str(Path(__file__).parents[1] / 'templates')),
        ]))
        page = env.get_template('product_labels/index.html').render(
            url_for=lambda endpoint, **kwargs: '/' + endpoint, app_version='test')
        self.assertIn('Stampa Etichette', page)
        self.assertIn('labelScan', page)
        self.assertIn('data-search="/search.quick_prices_data"', page)
        self.assertNotIn('developer.quick_prices_data', page)
        self.assertNotIn('.lbx', page)
        self.assertNotIn('.xls', page)
        self.assertNotIn('P-touch', page)

    def test_print_queue_snapshot_replay_and_privacy(self):
        self.post('/api/queue', self.data())
        row = self.get('/api/queue').json['rows'][0]
        path = '/api/queue/' + str(row['id']) + '/print'
        with patch('tools.quick_price_labels.print_label', return_value='IPP job 42') as printer:
            self.user.id = 2
            self.assertEqual(self.post(path, dict(revision=row['revision'])).status_code, 404)
            printer.assert_not_called()
            self.user.id = 1
            response = self.post(path, dict(revision=row['revision']))
            self.assertEqual(response.status_code, 200, response.json)
            args = printer.call_args.args
            self.assertEqual(args[0]['riga_1'], 'Vino Lampato')
            self.assertEqual(Decimal(args[0]['prezzo']), Decimal('14.90'))
            self.assertEqual(args[1:], ('normale', 2, 'WINE-19'))
            self.assertEqual(self.post(path, dict(revision=row['revision'])).status_code, 409)
            printer.assert_called_once()
        self.assertEqual(LabelPrintItem.query.count(), 1)

    def test_print_failure_keeps_queue_and_consumes_revision(self):
        from tools.quick_price_labels import LabelPrinterError
        self.post('/api/queue', self.data())
        row = self.get('/api/queue').json['rows'][0]
        path = '/api/queue/' + str(row['id']) + '/print'
        with patch('tools.quick_price_labels.print_label', side_effect=LabelPrinterError('Esito non verificato')) as printer:
            response = self.post(path, dict(revision=row['revision']))
            self.assertEqual(response.status_code, 502)
            self.assertTrue(response.json['queued'])
            self.assertEqual(response.json['revision'], row['revision'] + 1)
            self.assertEqual(self.post(path, dict(revision=row['revision'])).status_code, 409)
            printer.assert_called_once()
        self.assertEqual(LabelPrintItem.query.count(), 1)
        self.user.max_role_weight = 20
        self.user.active_roles = [SimpleNamespace(id=20, name='customer', weight=20)]
        self.assertEqual(self.post(path, dict(revision=row['revision'] + 1)).status_code, 403)

    def test_archive_barcode_uses_existing_links_without_overwriting_article(self):
        self.post('/api/queue', self.data())
        db.session.execute(Barcode.__table__.insert(), [
            dict(id=1, cod_bar='800111', id_art=101, cod_art='WINE-24'),
            dict(id=2, cod_bar='800222', id_art=None, cod_art='WINE-19'),
            dict(id=3, cod_bar='800333', id_art=102, cod_art='WINE-19'),
        ])
        db.session.commit()
        for barcode in ('800111', '800222'):
            result = self.get('/api/archive?q=' + barcode)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json['rows'][0]['source'], 'saved')
            self.assertEqual(result.json['rows'][0]['riga_1'], 'Vino Lampato')
        # A barcode on another vintage must recover the shared family label too.
        self.assertEqual(self.get('/api/archive?q=800333').json['rows'][0]['riga_1'], 'Vino Lampato')
        self.assertEqual(ProductLabelArticle.query.count(), 1)

    def test_queue_polling_only_removes_confirmed_success(self):
        self.post('/api/queue', self.data())
        with patch('tools.quick_price_labels.print_label', return_value='IPP job 42') as printer:
            response = self.post('/api/queue/process', {})
            self.assertEqual(response.status_code, 200, response.json)
            row = LabelPrintItem.query.one()
            self.assertEqual((row.status, row.job_id), ('printing', 42))
            with patch('tools.product_label_queue.get_label_job', return_value={'job-state': 5}):
                self.post('/api/queue/process', {})
                self.assertEqual(LabelPrintItem.query.count(), 1)
                current = self.get('/api/queue').json['rows'][0]
                self.assertEqual(self.client.delete('/developer/etichette/api/queue/' + str(current['id']),
                    json=dict(revision=current['revision'])).status_code, 409)
            with patch('tools.product_label_queue.get_label_job', return_value={'job-state': 9, 'job-state-reasons': ['job-completed-successfully']}):
                self.assertEqual(self.post('/api/queue/process', {}).json['completed'], 1)
            self.assertEqual(LabelPrintItem.query.count(), 0)
            self.assertEqual(ProductLabel.query.count(), 1)
            printer.assert_called_once()

    def test_queue_polling_error_unknown_and_completion_with_errors(self):
        from tools.label_ipp import LabelPrinterError
        self.post('/api/queue', self.data())
        with patch('tools.quick_price_labels.print_label', return_value='IPP job 42') as printer:
            self.post('/api/queue/process', {})
            with patch('tools.product_label_queue.get_label_job', side_effect=LabelPrinterError('Esito non verificato')):
                self.post('/api/queue/process', {})
            row = LabelPrintItem.query.one()
            self.assertEqual(row.status, 'error')
            self.assertEqual(row.job_id, 42)
            with patch('tools.product_label_queue.get_label_job', return_value={'job-state': 9, 'job-state-reasons': ['job-completed-with-errors']}):
                self.assertEqual(self.post('/api/queue/process', {}).json['completed'], 0)
            self.assertEqual(LabelPrintItem.query.one().status, 'error')
            printer.assert_called_once()

    def test_failed_or_interrupted_send_is_never_automatically_retried(self):
        from datetime import datetime, timedelta
        from tools.label_ipp import LabelPrinterError
        self.post('/api/queue', self.data())
        with patch('tools.quick_price_labels.print_label', side_effect=LabelPrinterError('Collegamento interrotto')) as printer:
            self.post('/api/queue/process', {})
            self.post('/api/queue/process', {})
            printer.assert_called_once()
        row = LabelPrintItem.query.one()
        row.status, row.error = 'printing', None
        row.submitted_at = datetime.utcnow() - timedelta(minutes=5)
        db.session.commit()
        self.post('/api/queue/process', {})
        self.assertEqual(LabelPrintItem.query.one().status, 'error')

    def test_queue_migration_preserves_existing_items_without_auto_print(self):
        import sqlalchemy as sa
        path = Path(__file__).parents[1] / 'migrations/versions/zi7d8e9f0a1b_label_print_job_status.py'
        spec = importlib.util.spec_from_file_location('queue_migration', path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        self.post('/api/queue', self.data())
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade(); module.upgrade()
                self.assertEqual(conn.execute(text('SELECT status FROM label_print_items')).scalar(), 'queued')
        engine = sa.create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE label_print_items (id INTEGER PRIMARY KEY, copies INTEGER NOT NULL)'))
            conn.execute(text('INSERT INTO label_print_items VALUES (1, 2)'))
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade(); module.upgrade()
                row = conn.execute(text('SELECT status, error, copies FROM label_print_items')).first()
                self.assertEqual(row.status, 'error')
                self.assertEqual(row.copies, 2)
                module.downgrade(); module.upgrade()
                self.assertEqual(conn.execute(text('SELECT status FROM label_print_items')).scalar(), 'error')

    def test_queue_processor_never_prints_another_users_rows(self):
        self.post('/api/queue', self.data())
        self.user.id = 2
        with patch('tools.quick_price_labels.print_label') as printer:
            self.assertEqual(self.post('/api/queue/process', {}).status_code, 200)
            printer.assert_not_called()
        self.user.id = 1
        self.assertEqual(self.get('/api/queue').json['rows'][0]['status'], 'queued')

    def test_staff_release_covers_page_search_editor_catalog_and_printing(self):
        staff = Role.query.filter_by(name='staff').one()
        office = Role.query.filter_by(name='office').one()
        staff.weight, office.weight = 45, 60
        db.session.commit()
        for role in (staff, office, Role.query.filter_by(name='dev').one()):
            self.user.max_role_weight, self.user.active_roles = role.weight, [role]
            with patch('routes.product_labels.render_template', return_value='labels'):
                self.assertEqual(self.get('').status_code, 200)
            for path in ('/api/queue', '/api/article/WINE-19', '/api/archive?q=Vino', '/api/catalog'):
                self.assertEqual(self.get(path).status_code, 200, (role.name, path))
            self.assertEqual(self.client.get('/search/prezzi-rapidi/dati?q=Vino',
                headers={'Content-Type':'application/json'}).status_code, 200)
        self.user.max_role_weight, self.user.active_roles = staff.weight, [staff]
        self.assertEqual(self.post('/api/queue', self.data()).status_code, 200)
        self.assertEqual(self.post('/api/classify', {'riga_1': 'Vino'}).status_code, 200)
        self.assertEqual(self.post('/api/catalog', {'kind': 'company', 'value': 'Azienda staff'}).status_code, 200)
        with patch('tools.quick_price_labels.print_label', return_value='IPP job 42'):
            self.assertEqual(self.post('/api/queue/process', {}).status_code, 200)
        with patch('tools.product_label_queue.get_label_job', return_value={'job-state': 9}):
            self.assertEqual(self.post('/api/queue/process', {}).json['completed'], 1)
        self.user.max_role_weight = staff.weight - 1
        for path in ('', '/api/queue', '/api/article/WINE-19', '/api/archive?q=Vino', '/api/catalog'):
            self.assertEqual(self.get(path).status_code, 403, path)
        for path in ('/api/queue', '/api/classify', '/api/catalog', '/api/queue/process', '/api/queue/1/print'):
            self.assertEqual(self.post(path, {}).status_code, 403, path)

    def test_staff_menu_and_existing_function_policy_migration(self):
        staff = Role.query.filter_by(name='staff').one()
        developer = Role.query.filter_by(name='dev').one()
        db.session.add(Menu(name='Stampa etichette', route='/developer/etichette',
                            minimum_role_id=developer.id, weight=developer.weight))
        db.session.add(FunctionAccessPolicy(function_key='product_labels.queue', label='Coda',
            mode='roles', minimum_role_id=developer.id, allowed_role_ids=[developer.id]))
        db.session.add(FunctionAccessPolicy(function_key='search.quick_prices_data', label='Prezzi',
            mode='minimum', minimum_role_id=staff.id, allowed_role_ids=[]))
        db.session.commit()
        path = Path(__file__).parents[1] / 'migrations/versions/zk9f0a1b2c3d_release_label_printing_to_staff.py'
        spec = importlib.util.spec_from_file_location('release_staff', path)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade(); module.upgrade()
                menu = conn.execute(text("SELECT minimum_role_id,weight FROM menus WHERE route='/developer/etichette'")).first()
                self.assertEqual((menu.minimum_role_id, menu.weight), (staff.id, staff.weight))
                policy = conn.execute(text("SELECT mode,minimum_role_id,allowed_role_ids FROM function_access_policies WHERE function_key='product_labels.queue'")).first()
                self.assertEqual((policy.mode, policy.minimum_role_id), ('minimum', staff.id))
                self.assertEqual(json.loads(policy.allowed_role_ids), [])
                self.assertEqual(conn.execute(text("SELECT minimum_role_id FROM function_access_policies WHERE function_key='search.quick_prices_data'")).scalar(), staff.id)
                module.downgrade(); module.upgrade()

    def test_seed_migration_is_idempotent_after_create_all(self):
        path=Path(__file__).parents[1]/'migrations/versions/zg5b6c7d8e9f_product_labels_draft.py'
        spec=importlib.util.spec_from_file_location('labels_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade();module.upgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM label_archive')).scalar(),1710)
                self.assertEqual(conn.execute(text('SELECT count(*) FROM label_catalog_keywords')).scalar(),120)
                self.assertEqual(conn.execute(text('SELECT count(*) FROM label_catalog_companies')).scalar(),0)
                module.downgrade()
                module.upgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM label_archive')).scalar(),1710)


if __name__=='__main__':unittest.main()
