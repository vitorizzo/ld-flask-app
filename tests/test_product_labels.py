import importlib.util
import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from extensions import db
from models import (Articoli, Role, Menu, ProductLabel, ProductLabelArticle, LabelPrintItem,
                    LabelCatalogCompany, LabelCatalogKeyword, LabelArchive)
from routes.product_labels import labels_bp
from tools.product_labels import base_code, clean_label, normalize, classify, export_xls
from tests import test_warehouse_price_filters as fixtures


class ProductLabelTests(unittest.TestCase):
    def setUp(self):
        fixtures.WarehousePriceFilterTests.setUp(self)
        self.client.application.register_blueprint(labels_bp,url_prefix='/developer/etichette')
        db.metadata.create_all(db.engine,tables=[Menu.__table__,ProductLabel.__table__,ProductLabelArticle.__table__,LabelPrintItem.__table__,LabelCatalogCompany.__table__,LabelCatalogKeyword.__table__,LabelArchive.__table__])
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
        self.assertEqual(self.get('/export/normale.xls').status_code,400)
        self.assertEqual(self.client.patch('/developer/etichette/api/queue/'+str(row['id']),json=dict(copies=5,revision=1)).status_code,404)
        self.user.id=1
        path='/developer/etichette/api/queue/'+str(row['id'])
        self.assertEqual(self.client.patch(path,json=dict(copies=5,revision=1)).status_code,200)
        self.assertEqual(self.client.delete(path,json=dict(revision=1)).status_code,409)
        self.assertEqual(self.client.delete(path,json=dict(revision=2)).status_code,200)
        self.assertEqual(ProductLabel.query.count(),1)
        self.user.max_role_weight=40;self.user.active_roles=[Role.query.filter_by(name='office').one()]
        self.assertEqual(self.get('/api/queue').status_code,403)
        self.assertEqual(self.post('/api/queue',self.data()).status_code,403)
        self.assertEqual(self.get('/export/normale.xls').status_code,403)

    def test_native_xls_contract_numeric_price_copies_and_layout(self):
        import xlrd
        self.post('/api/queue',self.data())
        data=self.data();data.update(article_code='A',riga_1='=literal',layout='catalogo',copies=3)
        self.post('/api/queue',data)
        for layout,copies in [('normale',2),('catalogo',3)]:
            response=self.get('/export/'+layout+'.xls')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data[:8],bytes.fromhex('d0cf11e0a1b11ae1'))
            workbook=xlrd.open_workbook(file_contents=response.data,formatting_info=True)
            sheet=workbook.sheet_by_name('Foglio1')
            self.assertEqual(sheet.row_values(0),['riga_1','riga_2','riga_3','riga_4','prezzo','Data_inserimento','Check'])
            self.assertEqual(sheet.nrows,copies+1)
            self.assertEqual(sheet.cell(1,4).ctype,xlrd.XL_CELL_NUMBER)
            self.assertAlmostEqual(sheet.cell_value(1,4),14.9)
            format_key=workbook.xf_list[sheet.cell_xf_index(1,4)].format_key
            self.assertEqual(workbook.format_map[format_key].format_str,r'\€\ #,##0.00')
            if layout=='catalogo':self.assertEqual(sheet.cell_value(1,0),'=literal')
            self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.assertEqual(LabelPrintItem.query.count(),2,'Export must not clear the list')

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
