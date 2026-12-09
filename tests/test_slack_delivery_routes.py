from datetime import date, datetime, time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from extensions import db
from models import (DeliveryRoute, DeliveryScheduleRule, DeliveryOverride, DeliveryRouteCustomer,
                    RouteOrderBoardEntry, CustomerOrder, CustomerRouteOrderReminder, SlackOrder)
from tools.slack_processor import SlackProcessor
from tests import test_kiosk_status_config as kiosk_fixtures


class SlackDeliveryRouteTests(unittest.TestCase):
    setUp_base = kiosk_fixtures.KioskStatusTests.setUp
    tearDown = kiosk_fixtures.KioskStatusTests.tearDown

    def setUp(self):
        self.setUp_base()
        db.metadata.create_all(db.engine, tables=[model.__table__ for model in (
            DeliveryRoute, DeliveryScheduleRule, DeliveryOverride, DeliveryRouteCustomer,
            RouteOrderBoardEntry, CustomerOrder, CustomerRouteOrderReminder)])
        self.route = DeliveryRoute(name='Tivoli', slack_channel_id='C0CMMNVJ1CP',
                                   default_weekday=1, default_time=time(10), frequency='weekly')
        self.second = DeliveryRoute(name='Pescara-Chieti', slack_channel_id='C0CPW0YQJCC',
                                    default_weekday=2, default_time=time(10), frequency='weekly')
        db.session.add_all([self.route, self.second]); db.session.commit()

    def delete(self):
        return self.client.delete(f'/kiosk/api/delivery-routes/{self.route.id}')

    def test_forwarded_orders_use_destination_channel_and_are_idempotent(self):
        processor = SlackProcessor()
        before = SlackOrder.query.count()
        with patch('tools.push_notifications.send_order_push_to_staff'):
            for index, route in enumerate((self.route, self.second)):
                event = dict(type='message', user='U_TEST', channel=route.slack_channel_id,
                    ts=f'179680843{index}.123456', text='', attachments=[dict(
                        is_msg_unfurl=True, is_share=True, channel_id='C_ORIGINAL',
                        text=f'Cliente {route.name}\n2 bottiglie', fallback='Autore: testo da non usare')])
                normalized = processor._normalize_message(event)
                processor._orders_side_effect(normalized)
                processor._orders_side_effect(normalized)
                order = SlackOrder.query.filter_by(slack_channel_id=route.slack_channel_id).one()
                self.assertEqual(order.route_id, route.id)
                self.assertEqual(order.customer_display, f'Cliente {route.name}')
                self.assertIn('2 bottiglie', order.raw_text)
                self.assertNotIn('Autore:', order.raw_text)
        self.assertEqual(SlackOrder.query.count(), before + 2)

    def test_forwarded_text_preserves_comment_and_ignores_link_fallbacks(self):
        processor = SlackProcessor()
        event = dict(text='Commento', attachments=[
            dict(is_msg_unfurl=True, text='Ordine originale'),
            dict(is_share=True, text='Ordine originale'),
            dict(text='Anteprima sito', fallback='Non e un ordine'),
        ])
        self.assertEqual(processor._extract_message_text(event), 'Commento\n\nOrdine originale')
        self.assertEqual(processor._extract_message_text(dict(attachments=[dict(fallback='Solo autore/link')])), '')
        self.assertIsNone(processor._normalize_message(dict(subtype='channel_join', text='Utente entrato')))
        self.assertEqual(processor._extract_message_text(dict(text='Ordine normale')), 'Ordine normale')

    def test_empty_route_deletes_only_its_configuration(self):
        db.session.add(DeliveryScheduleRule(route_id=self.route.id, scope='once', target_time=time(10)))
        db.session.add(DeliveryOverride(route_id=self.route.id, delivery_date=date.today(), type='cancel'))
        db.session.add(DeliveryRouteCustomer(route_id=self.route.id, registry_id=99))
        db.session.add(DeliveryRouteCustomer(route_id=self.second.id, registry_id=100))
        db.session.commit()
        route_id = self.route.id
        response = self.delete()
        self.assertEqual(response.status_code, 200, response.json)
        self.assertFalse(response.json['soft_deleted'])
        self.assertIsNone(db.session.get(DeliveryRoute, route_id))
        self.assertEqual(DeliveryScheduleRule.query.filter_by(route_id=route_id).count(), 0)
        self.assertEqual(DeliveryOverride.query.filter_by(route_id=route_id).count(), 0)
        self.assertEqual(DeliveryRouteCustomer.query.filter_by(route_id=self.second.id).count(), 1)

    def test_route_with_unpublished_board_entries_is_deactivated_without_detaching(self):
        entry = RouteOrderBoardEntry(route_id=self.route.id, registry_id=99,
            board_date=date.today(), planned_delivery_at=datetime.now(), status='da_chiamare')
        db.session.add(entry); db.session.commit()
        route_id = self.route.id
        response = self.delete()
        self.assertEqual(response.status_code, 200, response.json)
        self.assertTrue(response.json['soft_deleted'])
        self.assertFalse(db.session.get(DeliveryRoute, route_id).is_active)
        self.assertEqual(RouteOrderBoardEntry.query.one().route_id, route_id)

    def test_route_with_slack_orders_keeps_history(self):
        self.order.route_id = self.route.id; db.session.commit()
        response = self.delete()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json['soft_deleted'])
        self.assertEqual(db.session.get(SlackOrder, self.order.id).route_id, self.route.id)

    def test_delete_rollback_returns_json_and_keeps_route(self):
        with patch.object(db.session, 'commit', side_effect=RuntimeError('test commit failure')):
            response = self.delete()
        self.assertEqual(response.status_code, 500)
        self.assertFalse(response.json['ok'])
        self.assertTrue(db.session.get(DeliveryRoute, self.route.id).is_active)
        self.assertEqual(self.client.delete('/kiosk/api/delivery-routes/99999').status_code, 404)

    def test_route_delete_requires_staff(self):
        with patch('tools.role_required.get_current_user', return_value=SimpleNamespace(
                active_roles=[], max_role_weight=1)):
            response = self.client.delete(f'/kiosk/api/delivery-routes/{self.route.id}',
                                          content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(db.session.get(DeliveryRoute, self.route.id).is_active)


if __name__ == '__main__':
    unittest.main()
