import unittest
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from sqlalchemy import create_engine, text
from alembic.migration import MigrationContext
from alembic.operations import Operations
from extensions import db
from models import BoardCardEvent, SlackOrderEvent, SlackOrder, HolidayOrderCard
from tools.slack_processor import SlackProcessor
import test_kiosk_status_config as kiosk_tests
import test_holiday_orders as holiday_tests


class CustomerHistoryTests(unittest.TestCase):
    setUp=kiosk_tests.KioskStatusTests.setUp
    tearDown=kiosk_tests.KioskStatusTests.tearDown

    def history(self, ids=None):
        return self.client.get('/kiosk/api/order-history',query_string={'ids':ids or str(self.order.id)})

    def test_creation_change_actor_noop_rollback_and_delete_retention(self):
        self.assertEqual(self.history().json['events'][0]['action'],'Ordine creato')
        with patch('routes.kiosk.SlackProcessor'):
            self.client.post(f'/kiosk/api/order/{self.order.id}/set-status',json={'status':'evaso'})
        event=self.history().json['events'][0]
        self.assertEqual(event['actor'],'Mario Rossi');self.assertEqual(event['actor_id'],42)
        self.assertEqual(event['changes']['Stato'],dict(prima=dict(codice='acquisito',nome='Acquisito'),dopo=dict(codice='evaso',nome='Evaso')))
        self.assertTrue(event['at'].endswith('+00:00'))
        count=BoardCardEvent.query.count()
        self.client.post(f'/kiosk/api/order/{self.order.id}/set-status',json={'status':'evaso'})
        self.assertEqual(BoardCardEvent.query.count(),count)
        self.order.raw_text='Non salvato';db.session.flush();db.session.rollback()
        self.assertEqual(BoardCardEvent.query.count(),count)
        order_id=self.order.id;db.session.delete(self.order);db.session.commit()
        self.assertIsNone(db.session.get(SlackOrder,order_id))
        result=self.history(str(order_id))
        self.assertEqual(result.status_code,200);self.assertEqual(result.json['events'][0]['action'],'Ordine eliminato')

    def test_thread_material_has_no_private_urls_and_slack_actor_is_explicit(self):
        processor=object.__new__(SlackProcessor)
        def mutate(data):
            self.order.raw_text='Testo da Slack'
            db.session.add(SlackOrderEvent(order_id=self.order.id,type='append_text',payload=dict(text='Nota',client_ip='PRIVATE',
                attachments=[dict(title='ordine.pdf',url_private='SECRET',token='SECRET',size=123)])))
            db.session.commit()
        with patch.object(processor,'_orders_side_effect_impl',side_effect=mutate):
            processor._orders_side_effect({'data':{'user':'U123'}})
        events=self.history().json['events']
        self.assertTrue(any(e['action']=='Aggiunta al testo ordine' for e in events))
        self.assertEqual(events[0]['actor'],'Slack · U123')
        self.assertIsNone(events[0]['actor_id'])
        self.assertNotIn('SECRET',str(events));self.assertNotIn('PRIVATE',str(events))

    def test_group_scope_pagination_validation_and_permissions(self):
        other=SlackOrder(slack_channel_id='C1',slack_message_ts='2',slack_thread_ts='2',customer_display='Secondo',customer_key='2',order_date=self.order.order_date)
        db.session.add(other);db.session.commit()
        for i in range(52):
            db.session.add(SlackOrderEvent(order_id=other.id,type='note',payload={'text':str(i)}))
        db.session.commit()
        ids=f'{self.order.id},{other.id}'
        first=self.history(ids);self.assertEqual(len(first.json['events']),50);self.assertTrue(first.json['has_more'])
        second=self.client.get('/kiosk/api/order-history',query_string={'ids':ids,'page':2}).json
        self.assertEqual(len(second['events']),4);self.assertFalse(second['has_more'])
        self.assertEqual(first.headers['Cache-Control'],'private, no-store')
        for invalid in ['','x','0','1,x','9'*20,','.join(['1']*101)]:
            self.assertEqual(self.client.get('/kiosk/api/order-history',query_string={'ids':invalid}).status_code,400)
        self.assertEqual(self.history('999').status_code,404)
        with patch('tools.role_required.get_current_user',return_value=SimpleNamespace(active_roles=[],max_role_weight=0)):
            self.assertEqual(self.client.get('/kiosk/api/order-history?ids=1',content_type='application/json').status_code,403)


class HolidayHistoryTests(unittest.TestCase):
    setUp=holiday_tests.HolidayOrderTests.setUp
    tearDown=holiday_tests.HolidayOrderTests.tearDown
    create=holiday_tests.HolidayOrderTests.create
    workflow=holiday_tests.HolidayOrderTests.workflow
    proposal=holiday_tests.HolidayOrderTests.proposal
    approved=holiday_tests.HolidayOrderTests.approved

    def events(self,card):
        return self.client.get(f"/holiday-orders/api/board/cards/{card['id']}/history").json['events']

    def test_versions_supply_preparation_delivery_archival_and_conflict(self):
        card=self.approved();events=self.events(card)
        self.assertEqual(events[0]['actor'],'Mario Rossi')
        self.assertTrue(any(e['action']=='Proposta approvata' for e in events))
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=3,note='Primo lotto').json['card']
        self.assertEqual(self.events(card)[0]['changes']['Pacchi preparati'],dict(prima=0,dopo=3))
        self.assertEqual(self.events(card)[0]['changes']['Nota avanzamento']['dopo'],'Primo lotto')
        card=self.workflow(card,'progress',kind='delivered',quantity=2).json['card']
        self.assertEqual(self.events(card)[0]['changes']['Pacchi consegnati'],dict(prima=0,dopo=2))
        count=len(self.events(card));self.workflow(card,'progress',kind='delivered',quantity=99)
        self.assertEqual(len(self.events(card)),count)
        endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        response=self.client.put(endpoint,json=dict(revision=card['revision'],column_id=2,is_archived=True))
        self.assertEqual(response.status_code,200,response.json)
        change=self.events(card)[0]['changes'];self.assertEqual(change['Colonna']['dopo'],'Pronti');self.assertTrue(change['Archiviata']['dopo'])
        count=len(self.events(card));self.client.put(endpoint,json=dict(revision=1,notes='Obsoleta'))
        self.assertEqual(len(self.events(card)),count)

    def test_old_card_no_backfill_noop_and_permissions(self):
        card=HolidayOrderCard(title='Vecchia',column_id=1);db.session.add(card);db.session.commit()
        row={'id':card.id};self.assertEqual(self.events(row),[])
        endpoint=f'/holiday-orders/api/board/cards/{card.id}'
        self.client.put(endpoint,json=dict(revision=1,notes=''))
        self.assertEqual(self.events(row),[])
        self.user.max_role_weight=30
        self.assertEqual(self.client.get(endpoint+'/history',content_type='application/json').status_code,403)

    def test_dispatch_draft_publish_and_idempotent_retry(self):
        from datetime import time
        from models import DeliveryRoute,BusinessRegistry,OrderStatus,CustomerOrder,BusinessRegistryContact,WineCard
        db.metadata.create_all(db.engine,tables=[SlackOrder.__table__,SlackOrderEvent.__table__,OrderStatus.__table__,CustomerOrder.__table__,BusinessRegistryContact.__table__,WineCard.__table__])
        from sqlalchemy import inspect
        from sqlalchemy.schema import CreateTable
        with db.engine.begin() as conn:
            for table in {r.mapper.class_.__table__ for model in [BusinessRegistry,DeliveryRoute] for r in inspect(model).relationships if r.lazy=='selectin'}:
                if not inspect(conn).has_table(table.name):conn.execute(CreateTable(table))
        db.session.add(DeliveryRoute(id=7,name='Giro prova',slack_channel_id='C1',default_weekday=0,default_time=time(10)))
        db.session.add(BusinessRegistry(id=101,kind='customer',source='manual',source_code='C101',display_name='Azienda'))
        db.session.commit();self.app.config['SLACK_BOT_TOKEN']='test-only'
        card=self.create(customer_id=101,deliveries=[dict(quantity=50,place='Sede',method='delivery',requested_date='2026-12-20')]).json['card']
        card=self.proposal(card).json['card'];card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        endpoint=f"/holiday-orders/api/board/cards/{card['id']}/deliveries/{card['deliveries'][0]['id']}/dispatch"
        with patch('tools.slack_api.SlackAPI'),patch('tools.order_attachments.post_order_message',side_effect=RuntimeError('Offline')):
            draft=self.client.post(endpoint,json=dict(route_id=7))
        self.assertTrue(draft.json['draft']);self.assertEqual(self.events(card)[0]['action'],'Destinazione inserita in Plancia')
        with patch('tools.slack_api.SlackAPI'),patch('tools.order_attachments.post_order_message',return_value={'ts':'1.1'}),patch('tools.push_notifications.send_order_push_to_staff'):
            published=self.client.post(endpoint,json=dict(route_id=7))
            self.assertTrue(published.json['published'],published.json)
            self.assertEqual(self.events(card)[0]['action'],'Consegna pubblicata in Bacheca')
            count=len(self.events(card));self.client.post(endpoint,json=dict(route_id=7))
            self.assertEqual(len(self.events(card)),count)


class MigrationTests(unittest.TestCase):
    def test_migration_repeat_preserves_history_refuses_bad_schema_and_offline(self):
        spec=importlib.util.spec_from_file_location('board_history_migration',Path('migrations/versions/ze3f4a5b6c7d_board_card_history.py'))
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with create_engine('sqlite://').begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade();module.upgrade()
                module.downgrade();BoardCardEvent.__table__.create(conn);module.upgrade()
                conn.execute(text("INSERT INTO board_card_events (board,card_id,card_title,actor_name,created_at,action,changes) VALUES ('customer',1,'Ordine','Mario','2026-12-04','Created','{}')"))
                module.upgrade();self.assertEqual(conn.execute(text('SELECT count(*) FROM board_card_events')).scalar(),1)
                module.downgrade();conn.execute(text('CREATE TABLE board_card_events (id INTEGER PRIMARY KEY)'))
                with self.assertRaises(RuntimeError):module.upgrade()
        from io import StringIO
        output=StringIO()
        with Operations.context(MigrationContext.configure(dialect_name='postgresql',opts={'as_sql':True,'output_buffer':output})):module.upgrade()
        self.assertIn('CREATE TABLE board_card_events',output.getvalue())


if __name__=='__main__':unittest.main()
