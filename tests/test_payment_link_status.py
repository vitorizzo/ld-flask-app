import hashlib
import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from cryptography.fernet import Fernet
from flask import Flask, jsonify
from flask_login import LoginManager
from sqlalchemy import BigInteger, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles

from extensions import db
from models import (AdministrationPaymentLink as Link, AdministrationPaymentLinkDelivery,
                    AppPreference, BusinessRegistry, CustomerPaymentCase, CustomerPaymentEvent,
                    CustomerPaymentAllocation, CustomerPaymentEvidence, CustomerAccountingItemState, User, Role, FunctionAccessPolicy)
from routes.administration import administration_bp
from routes.customer_account import customer_account_bp
from tools.nexi_xpay import NexiXPayClassic, NexiXPayError
from tools.payment_link_status import apply_status, apply_classic_report, associate_customer, customer_links, sync_payment_links


@compiles(JSONB, 'sqlite')
def sqlite_json(type_, compiler, **kwargs):
    return 'JSON'


@compiles(BigInteger, 'sqlite')
def sqlite_bigint(type_, compiler, **kwargs):
    return 'INTEGER'


class PaymentLinkTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__, template_folder=str(Path('templates').resolve()))
        app.config.update(TESTING=True, SECRET_KEY='test', SQLALCHEMY_DATABASE_URI='sqlite://',
                          FERNET_KEY=Fernet.generate_key().decode(), NEXI_XPAY_ALIAS='test_alias',
                          NEXI_XPAY_MAC_KEY='test_key', NEXI_XPAY_API_KEY='test_api', NEXI_XPAY_ENVIRONMENT='sandbox')
        db.init_app(app)
        app.register_blueprint(administration_bp, url_prefix='/administration')
        app.register_blueprint(customer_account_bp, url_prefix='/customer-account')
        app.add_url_rule('/login', endpoint='auth.login', view_func=lambda: 'login')
        self.ctx = app.app_context(); self.ctx.push(); self.client = app.test_client()
        self.user = NS(id=1, name='Office', surname='Test', email='office@example.com',
                       is_authenticated=True, is_active=True, is_anonymous=False,
                       max_role_weight=40, active_roles=[NS(id=1, name='office', weight=40)])
        LoginManager(app).user_loader(lambda _: self.user)
        self.auth = patch('tools.role_required.get_current_user', side_effect=lambda: self.user); self.auth.start()
        with self.client.session_transaction() as session: session['_user_id'] = '1'
        tables = [Role, FunctionAccessPolicy, AppPreference, BusinessRegistry, User, CustomerPaymentCase, CustomerAccountingItemState,
                  CustomerPaymentEvent, CustomerPaymentAllocation, CustomerPaymentEvidence, Link, AdministrationPaymentLinkDelivery]
        db.metadata.create_all(db.engine, tables=[m.__table__ for m in tables])
        db.session.add(Role(id=1, name='office', weight=40))
        db.session.add_all([BusinessRegistry(id=1, kind='customer', display_name='Cliente senza email',
            source='test', source_code='00123', is_active=True),
            BusinessRegistry(id=2, kind='supplier', display_name='Fornitore', source='test', source_code='9', is_active=True),
            BusinessRegistry(id=3, kind='customer', display_name='Altro cliente', source='test', source_code='00124', is_active=True)])
        db.session.commit()

    def tearDown(self):
        self.auth.stop(); db.session.remove(); self.ctx.pop()

    def link(self, id=1, registry_id=1, provider='nexi_xpay_classic', **kwargs):
        item = Link(id=id, created_by_user_id=1, registry_id=registry_id, amount=Decimal('12.50'),
                    description='Acconto', status='active', currency='EUR', provider=provider,
                    provider_order_id=f'PL{id}', provider_environment='sandbox',
                    payment_url='https://example.com/pay', expires_at=datetime.now(timezone.utc)+timedelta(days=1), **kwargs)
        db.session.add(item); db.session.commit(); return item

    def row(self, **kwargs):
        return dict(codiceTransazione='PL1', importo='1250', divisa='EUR', stato='1',
                    statoEsteso='Pagamento Effettuato Correttamente', **kwargs)

    def callback(self, outcome='OK', amount='1250'):
        values = dict(codTrans='PL1', alias='test_alias', importo=amount, divisa='EUR',
                      data='20261230', orario='120000', codAut='TEST', esito=outcome)
        values['mac'] = NexiXPayClassic.from_app().response_mac(values)
        return values

    def test_customer_lookup_includes_no_email_and_excludes_suppliers(self):
        response = self.client.get('/administration/payment-links/customers?q=Cliente')
        self.assertEqual(response.status_code, 200)
        self.assertEqual({x['id'] for x in response.json['items']}, {1, 3})
        self.assertEqual(self.client.get('/administration/payment-links/customers?q=Fornitore').json['items'], [])

    def test_create_association_independent_from_recipient_and_invalid_before_provider(self):
        with patch('routes.administration.NexiXPayClassic.request_paymail', return_value=NS(operation_id='op', payment_url='https://example.com/pay')) as api:
            for invalid in [2, 999, True]:
                result = self.client.post('/administration/payment-links', json=dict(amount='12,50', description='Acconto', registry_id=invalid))
                self.assertEqual(result.status_code, 400)
            api.assert_not_called()
            result = self.client.post('/administration/payment-links', json=dict(amount='12,50', description='Acconto', registry_id=1))
            self.assertEqual(result.status_code, 201, result.json)
        link = Link.query.one()
        self.assertEqual(link.registry_id, 1)
        self.assertEqual(link.provider_environment, 'sandbox')
        self.assertEqual(AdministrationPaymentLinkDelivery.query.count(), 0)
        self.assertEqual(CustomerPaymentCase.query.count(), 0)

    def test_signed_callbacks_idempotent_and_paid_never_downgraded(self):
        link = self.link()
        for outcome in ['OK', 'OK', 'KO', 'ANNULLO']:
            result = self.client.post('/administration/payment-links/nexi/notification', data=self.callback(outcome))
            self.assertEqual(result.status_code, 200)
        db.session.refresh(link)
        self.assertEqual(link.status, 'paid')
        self.assertEqual(CustomerPaymentCase.query.count(), 1)
        self.assertEqual(CustomerPaymentEvent.query.count(), 1)
        self.assertEqual(link.payment_case.status, 'awaiting_accounting')
        self.assertEqual(link.payment_case.registry_id, 1)
        self.assertEqual(link.payment_case.allocations, [])

    def test_callbacks_reject_bad_signature_amount_currency_environment(self):
        link = self.link()
        for change in [dict(mac='bad'), dict(importo='1251'), dict(divisa='USD')]:
            values = self.callback(); values.update(change)
            result = self.client.post('/administration/payment-links/nexi/notification', data=values)
            self.assertEqual(result.status_code, 400)
        link.provider_environment='production';db.session.commit()
        self.assertEqual(self.client.post('/administration/payment-links/nexi/notification', data=self.callback()).status_code, 400)
        self.assertEqual(CustomerPaymentCase.query.count(), 0)

    def test_no_customer_confirmation_queue_and_later_association(self):
        link = self.link(registry_id=None)
        apply_status(link, 'paid', source='test'); db.session.commit()
        self.assertIsNone(link.payment_case.registry_id)
        with patch('routes.customer_account.render_template', side_effect=lambda template, **ctx: jsonify(ids=[x.id for x in ctx['cases'].items])):
            self.assertEqual(self.client.get('/customer-account/office/payment-communications').json['ids'], [link.payment_case_id])
        result = self.client.post('/administration/payment-links/1/customer', json=dict(registry_id=1))
        self.assertEqual(result.status_code, 200)
        db.session.refresh(link.payment_case)
        self.assertEqual(link.payment_case.registry_id, 1)
        self.assertEqual(self.client.post('/administration/payment-links/1/customer', json=dict(registry_id=3)).status_code, 400)
        self.assertEqual([x.id for x in customer_links(1)], [1]); self.assertEqual(customer_links(3), [])

    def test_report_errors_never_confirm_and_retry_recovers(self):
        link = self.link()
        with patch('tools.payment_link_status.NexiXPayClassic.report_paymail', side_effect=NexiXPayError('Non disponibile')):
            result = sync_payment_links()
        self.assertEqual(result['errors'], 1); db.session.refresh(link)
        self.assertEqual(link.status, 'active'); self.assertTrue(link.status_check_error)
        with patch('tools.payment_link_status.NexiXPayClassic.report_paymail', return_value=[self.row()]):
            result = sync_payment_links()
        self.assertEqual(result['errors'], 0); db.session.refresh(link)
        self.assertEqual(link.status, 'paid'); self.assertIsNone(link.status_check_error)
        self.assertEqual(CustomerPaymentCase.query.count(), 1)

    def test_report_validates_reference_amount_unknown_outcome_and_duplicate_matches(self):
        link = self.link()
        for field, value in [('importo', '1251'), ('divisa', 'USD'), ('codiceTransazione', 'OTHER'), ('statoEsteso', 'Unknown')]:
            row = self.row(); row[field]=value
            with self.assertRaises(NexiXPayError): apply_classic_report(link, row)
        with patch('tools.payment_link_status.NexiXPayClassic.report_paymail', return_value=[self.row(), self.row()]):
            self.assertEqual(sync_payment_links()['errors'], 1)
        self.assertEqual(CustomerPaymentCase.query.count(), 0)

    def test_expired_link_can_receive_late_confirmation(self):
        link=self.link();link.expires_at=datetime.now(timezone.utc)-timedelta(hours=1);db.session.commit()
        self.assertEqual(link.effective_status, 'expired')
        link.status='expired';db.session.commit()
        with patch('tools.payment_link_status.NexiXPayClassic.report_paymail', return_value=[self.row()]): sync_payment_links()
        db.session.refresh(link); self.assertEqual(link.effective_status, 'paid')

    def test_v2_callback_and_order_polling_use_same_case(self):
        link=self.link(provider='nexi_xpay', provider_security_token='test-token')
        operation=dict(orderId='PL1', operationAmount='1250', operationCurrency='EUR', channelDetail='PAY_BY_LINK',
                       operationResult='EXECUTED', operationType='CAPTURE', operationId='capture1')
        self.assertEqual(self.client.post('/administration/payment-links/nexi/notification', json=dict(operation=operation,securityToken='wrong')).status_code,400)
        with patch('tools.payment_link_status.NexiXPayClient.get_order', return_value={'orderStatus':{'operations':[operation]}}):
            self.assertEqual(sync_payment_links()['errors'],0)
        self.assertEqual(self.client.post('/administration/payment-links/nexi/notification', json=dict(operation=operation,securityToken='test-token',eventId='event1')).status_code,200)
        self.assertEqual(CustomerPaymentCase.query.count(),1)

    def test_accounting_workflow_does_not_change_paid_status_and_requires_customer(self):
        link=self.link(registry_id=None);apply_status(link,'paid',source='test');db.session.commit()
        url=f'/customer-account/office/cases/{link.payment_case_id}'
        self.client.post(url,data=dict(status='accounted'))
        db.session.refresh(link.payment_case);self.assertEqual(link.payment_case.status,'awaiting_accounting')
        self.assertEqual(self.client.post(url,data=dict(status='checkout_ready')).status_code,400)
        self.client.post('/administration/payment-links/1/customer',json=dict(registry_id=1))
        self.client.post(url,data=dict(status='accounted'))
        db.session.refresh(link);self.assertEqual(link.status,'paid');self.assertEqual(link.payment_case.status,'accounted')

    def test_office_access_required(self):
        self.link()
        self.user.active_roles=[NS(id=2,name='customer',weight=1)];self.user.max_role_weight=1
        for url in ['/administration/payment-links','/administration/payment-links/customers?q=Cliente','/customer-account/office/payment-communications']:
            self.assertEqual(self.client.get(url, headers={'Accept': 'application/json', 'Content-Type': 'application/json'}).status_code,403)
        self.assertEqual(self.client.post('/administration/payment-links/1/customer',json=dict(registry_id=1)).status_code,403)

    def test_home_includes_paid_filter_and_customer(self):
        link=self.link();apply_status(link,'paid',source='test');db.session.commit()
        with patch('routes.administration.render_template', side_effect=lambda template, **ctx: jsonify(ids=[x.id for x in ctx['links'].items])):
            self.assertEqual(self.client.get('/administration/payment-links').json['ids'],[1])
            self.assertEqual(self.client.get('/administration/payment-links?status=paid&q=00123').json['ids'],[1])
            self.assertEqual(self.client.get('/administration/payment-links?status=active').json['ids'],[])

    def test_migration_idempotent_on_create_all_preserves_links(self):
        self.link()
        path=Path('migrations/versions/zn2b3c4d5e6f_payment_link_customers.py')
        spec=importlib.util.spec_from_file_location('pbl_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with db.engine.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade();module.upgrade();module.downgrade();module.upgrade()
        self.assertEqual(Link.query.count(),1)


class PayMailTransportTests(unittest.TestCase):
    def test_signed_report_contract_and_invalid_signature(self):
        client=NexiXPayClassic('alias','key')
        body=dict(esito='OK', idOperazione='report1',timeStamp='1234',paymail=[])
        body['mac']=hashlib.sha1(b'esito=OKidOperazione=report1timeStamp=1234key').hexdigest()
        session=NS(post=unittest.mock.Mock(return_value=NS(status_code=200,json=lambda:body)))
        from datetime import date
        self.assertEqual(client.report_paymail(date(2026,12,30),date(2026,12,30),session=session),[])
        args=session.post.call_args
        self.assertTrue(args.args[0].endswith('/ecomm/api/bo/ReportPayMail'))
        self.assertEqual(args.kwargs['json']['linkCreatiDal'],'30/12/2026')
        self.assertFalse(args.kwargs['allow_redirects'])
        body['mac']='bad'
        with self.assertRaises(NexiXPayError): client.report_paymail(date.today(),date.today(),session=session)
