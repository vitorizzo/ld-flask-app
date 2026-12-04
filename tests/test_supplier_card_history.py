import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from sqlalchemy import create_engine, text, inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations
from extensions import db
from models import SupplierCardEvent, SupplierBoardCard
from tools.supplier_card_history import record, snapshot
import test_supplier_board as board


class SupplierHistoryTests(unittest.TestCase):
    setUp = board.SupplierBoardTests.setUp
    tearDown = board.SupplierBoardTests.tearDown

    def create(self):
        response=self.client.post('/supplier-orders/api/board/cards',json=dict(title='Arrivo',column_id=1,supplier_id=1))
        self.assertEqual(response.status_code,201,response.json)
        return response.json['card']['id']

    def events(self, card_id):
        return self.client.get(f'/supplier-orders/api/board/cards/{card_id}/history').json['events']

    def test_actor_before_after_and_deleted_card_retention(self):
        card_id=self.create();events=self.events(card_id)
        self.assertEqual(events[0]['actor'],'Mario Rossi');self.assertEqual(events[0]['actor_id'],42)
        self.assertTrue(events[0]['at'].endswith('+00:00'))
        self.assertEqual(events[0]['changes']['Fornitore']['dopo']['nome'],'Fornitore prova')
        url=f'/supplier-orders/api/board/cards/{card_id}'
        self.assertEqual(self.client.put(url,json=dict(column_id=2,notes='Arrivata',is_archived=True)).status_code,200)
        changes=self.events(card_id)[0]['changes']
        self.assertEqual(changes['Colonna'],dict(prima='In Arrivo',dopo='Ultimate'))
        self.assertEqual(changes['Archiviata'],dict(prima=False,dopo=True))
        self.client.put(url,json=dict(is_archived=False,supplier_id=None))
        self.assertIsNone(self.events(card_id)[0]['changes']['Fornitore']['dopo'])
        self.assertEqual(self.client.delete(url).status_code,200)
        self.assertIsNone(db.session.get(SupplierBoardCard,card_id))
        self.assertEqual(self.events(card_id)[0]['action'],'Scheda eliminata')
        self.assertEqual(len(self.events(card_id)),4)

    def test_noop_invalid_stale_and_rollback_do_not_create_events(self):
        card_id=self.create();url=f'/supplier-orders/api/board/cards/{card_id}'
        self.assertEqual(self.client.put(url,json=dict(notes='')).status_code,200)
        self.assertEqual(len(self.events(card_id)),1)
        self.assertEqual(self.client.put(url,json=dict(supplier_id=2)).status_code,400)
        self.assertEqual(self.client.put(url,json=dict(notes='stale',revision=1)).status_code,409)
        self.assertEqual(len(self.events(card_id)),1)
        card=db.session.get(SupplierBoardCard,card_id)
        before=snapshot(card);card.notes='Uncommitted'
        record(card,'Scheda modificata',before);db.session.flush();db.session.rollback()
        self.assertEqual(len(self.events(card_id)),1)
        self.assertEqual(db.session.get(SupplierBoardCard,card_id).notes,'')

    def test_sections_and_configuration_deletion_are_recorded(self):
        response=self.client.post('/supplier-orders/api/board/sections',json=dict(name='Lotti',order_index=0))
        section=response.json['sections'][0]
        card_id=self.create();url=f'/supplier-orders/api/board/cards/{card_id}'
        self.client.put(url,json=dict(sections={str(section['id']):'<p>Controllare</p>'}))
        self.assertIn('Lotti',self.events(card_id)[0]['changes']['Sezioni']['dopo'])
        response=self.client.put(f"/supplier-orders/api/board/sections/{section['id']}",json=dict(name='Verifica lotti',order_index=1,revision=1))
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.events(card_id)[0]['action'],'Configurazione sezione modificata')
        self.client.delete(f"/supplier-orders/api/board/sections/{section['id']}",json=dict(revision=2,confirm=True,card_count=1))
        self.assertEqual(self.events(card_id)[0]['action'],'Sezione eliminata dalla configurazione')

    def test_pagination_permission_and_no_historical_backfill(self):
        card=SupplierBoardCard(title='Storica',column_id=1);db.session.add(card);db.session.commit()
        self.assertEqual(self.events(card.id),[])
        for i in range(55): record(card,'Test',{},dict(Numero=i))
        db.session.commit()
        response=self.client.get(f'/supplier-orders/api/board/cards/{card.id}/history')
        self.assertEqual(len(response.json['events']),50);self.assertTrue(response.json['has_more'])
        second=self.client.get(f'/supplier-orders/api/board/cards/{card.id}/history?page=2').json
        self.assertEqual(len(second['events']),5);self.assertFalse(second['has_more'])
        self.assertEqual(response.headers['Cache-Control'],'private, no-store')
        with patch('tools.role_required.get_current_user',return_value=SimpleNamespace(active_roles=[SimpleNamespace(id=1,name='staff',weight=30)],max_role_weight=30)):
            self.assertEqual(self.client.get(f'/supplier-orders/api/board/cards/{card.id}/history',headers={'Content-Type':'application/json'}).status_code,403)
        self.assertEqual(self.client.get('/supplier-orders/api/board/cards/999/history').status_code,404)

    def test_migration_new_existing_incompatible_offline_and_downgrade(self):
        spec=importlib.util.spec_from_file_location('supplier_history_migration',Path('migrations/versions/zd2e3f4a5b6c_supplier_card_history.py'))
        migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
        card_id=self.create()
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                migration.upgrade()
        self.assertEqual(len(self.events(card_id)),1)
        with create_engine('sqlite://').begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                migration.upgrade();migration.upgrade()
                conn.execute(text("INSERT INTO supplier_card_events (card_id,card_title,actor_name,created_at,action,changes) VALUES (9,'Old','User','2026-12-04','Created','{}')"))
                migration.upgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM supplier_card_events')).scalar(),1)
                migration.downgrade();self.assertNotIn('supplier_card_events',inspect(conn).get_table_names())
                conn.execute(text('CREATE TABLE supplier_card_events (id INTEGER PRIMARY KEY)'))
                with self.assertRaises(RuntimeError):migration.upgrade()
        from io import StringIO
        output=StringIO()
        with Operations.context(MigrationContext.configure(dialect_name='postgresql',opts={'as_sql':True,'output_buffer':output})):
            migration.upgrade()
        self.assertIn('CREATE TABLE supplier_card_events',output.getvalue())


if __name__=='__main__':unittest.main()
