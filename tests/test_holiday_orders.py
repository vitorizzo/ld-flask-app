import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from flask import Flask
from sqlalchemy import create_engine, text
from alembic.migration import MigrationContext
from alembic.operations import Operations
from extensions import db
from models import (BoardCardEvent, HolidayOrderColumn, HolidayOrderCard, HolidayOrderProposal, HolidayOrderProgress,
                    HolidayOrderSection, HolidayOrderCardSection, HolidayOrderDelivery,
                    HolidayOrderSupply, HolidayOrderSupplyEvent, BusinessRegistry, Role, FunctionAccessPolicy)
from routes.holiday_orders import holiday_orders_bp
from models import DeliveryRoute, DeliveryRouteCustomer, RouteOrderBoardEntry
import test_supplier_board  # SQLite compiler for the project's JSONB types.


class HolidayOrderTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(TESTING=True,SQLALCHEMY_DATABASE_URI='sqlite://')
        db.init_app(self.app);self.app.register_blueprint(holiday_orders_bp,url_prefix='/holiday-orders')
        self.ctx=self.app.app_context();self.ctx.push()
        db.metadata.create_all(db.engine,tables=[m.__table__ for m in [DeliveryRoute,DeliveryRouteCustomer,RouteOrderBoardEntry,BoardCardEvent,Role,FunctionAccessPolicy,BusinessRegistry,HolidayOrderColumn,HolidayOrderCard,HolidayOrderProposal,HolidayOrderProgress,HolidayOrderSection,HolidayOrderCardSection,HolidayOrderDelivery,HolidayOrderSupply,HolidayOrderSupplyEvent]])
        codes=['waiting_products','completed','processing','billing','delivery']
        db.session.add_all([HolidayOrderSection(id=i+1,name=name,code=codes[i],order_index=i) for i,name in enumerate(
            ['In attesa di prodotti','Completati','In lavorazione','Fatturazione','Consegna'])])
        db.session.add(Role(id=1,name='office',weight=40))
        db.session.add_all([HolidayOrderColumn(id=1,name='Da preparare',order_index=0),HolidayOrderColumn(id=2,name='Pronti',order_index=1)])
        db.session.commit()
        self.user=SimpleNamespace(id=42,name='Mario',surname='Rossi',active_roles=[SimpleNamespace(id=1,name='office',weight=40)],max_role_weight=40)
        self.auth=patch('tools.role_required.get_current_user',return_value=self.user);self.auth.start()
        self.client=self.app.test_client()

    def tearDown(self):
        self.auth.stop();db.session.remove();self.ctx.pop()

    def create(self,**extra):
        return self.client.post('/holiday-orders/api/board/cards',json=dict(title='Cesto Rossi',column_id=1,customer='Rossi',holiday='Natale 2026',order_text='2 confezioni',**extra))

    def test_persistence_move_archive_restore_and_conflict(self):
        response=self.create(expected_date='2026-12-23');self.assertEqual(response.status_code,201)
        card=response.json['card'];endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        moved=self.client.put(endpoint,json=dict(column_id=2,revision=card['revision']))
        self.assertEqual(moved.status_code,200);self.assertEqual(moved.json['card']['order_text'],'2 confezioni')
        self.assertEqual(self.client.put(endpoint,json=dict(notes='stale',revision=1)).status_code,409)
        archived=self.client.put(endpoint,json=dict(is_archived=True,revision=2));self.assertEqual(archived.status_code,200)
        self.assertEqual(self.client.get('/holiday-orders/api/board').json['cards'],[])
        self.assertEqual(len(self.client.get('/holiday-orders/api/board?archived=1').json['cards']),1)
        self.assertEqual(self.client.put(endpoint,json=dict(is_archived=False,revision=3)).status_code,200)
        self.assertEqual(len(self.client.get('/holiday-orders/api/board').json['cards']),1)

    def test_validation_does_not_mutate(self):
        for payload in [[],dict(title='',column_id=1),dict(title='X',column_id=True),dict(title='X',column_id=999),dict(title='X',column_id=1,expected_date='2026-02-30'),dict(title='X',column_id=1,notes=123),dict(title='X',column_id=1,is_archived='false')]:
            self.assertEqual(self.client.post('/holiday-orders/api/board/cards',json=payload).status_code,400)
        self.assertEqual(HolidayOrderCard.query.count(),0)
        self.assertEqual(self.client.put('/holiday-orders/api/board/cards/999',json={'revision':1}).status_code,404)

    def test_permissions(self):
        self.user.max_role_weight=30
        self.assertEqual(self.create().status_code,403)
        self.assertEqual(self.client.get('/holiday-orders/api/board',content_type='application/json').status_code,403)
        self.assertEqual(self.client.post('/holiday-orders/api/board/cards/1/workflow',json={'action':'proposal','revision':1}).status_code,403)
        self.assertEqual(self.client.get('/holiday-orders/api/board/columns',content_type='application/json').status_code,403)
        self.assertEqual(self.client.put('/holiday-orders/api/board/columns',json={}).status_code,403)

    def test_customer_link_uses_registry_name_without_changing_title(self):
        db.session.add(BusinessRegistry(id=101,kind='customer',source='manual',source_code='C101',display_name='Cliente aziendale Rossi'))
        db.session.commit()
        response=self.create(customer_id=101);self.assertEqual(response.status_code,201,response.json);card=response.json['card']
        self.assertEqual(card['title'],'Cesto Rossi');self.assertEqual(card['customer'],'Cliente aziendale Rossi')
        self.assertEqual(card['customer_id'],101);self.assertEqual(card['customer_code'],'C101')
        db.session.execute(BusinessRegistry.__table__.update().where(BusinessRegistry.id==101).values(display_name='Nuova ragione sociale Rossi'))
        db.session.commit()
        saved=self.client.get('/holiday-orders/api/board').json['cards'][0]
        self.assertEqual(saved['customer'],'Nuova ragione sociale Rossi');self.assertEqual(saved['title'],'Cesto Rossi')
        response=self.client.put(f"/holiday-orders/api/board/cards/{card['id']}",json=dict(revision=card['revision'],title='Pacchi dipendenti',customer_id=101,customer='Nome contraffatto'))
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['card']['title'],'Pacchi dipendenti');self.assertEqual(response.json['card']['customer'],'Nuova ragione sociale Rossi')

    def test_customer_link_validation_and_legacy_name_preservation(self):
        db.session.add_all([BusinessRegistry(id=102,kind='supplier',source='manual',source_code='S102',display_name='Fornitore'),
                            BusinessRegistry(id=103,kind='customer',source='manual',source_code='C103',display_name='Cliente inattivo',is_active=False)])
        db.session.commit()
        for value in [True,102,103,999]:self.assertEqual(self.create(customer_id=value).status_code,400)
        self.assertEqual(self.create(customer_id=None).status_code,400)
        card=self.create().json['card']
        response=self.client.put(f"/holiday-orders/api/board/cards/{card['id']}",json=dict(revision=card['revision'],customer_id=None,customer=card['customer'],notes='Nome storico conservato'))
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['card']['customer'],'Rossi')

    def test_category_sections_persist_sanitize_clear_and_preserve_in_workflow(self):
        card=self.create(sections={'1':'<p>Mancano <strong>10 bottiglie</strong><script>alert(1)</script><img src=x onerror=alert(1)></p>','4':'<p>Fattura a fine consegna</p>'}).json['card']
        self.assertEqual(len(card['sections']),2)
        self.assertNotIn('script',card['sections'][0]['content_html']);self.assertNotIn('<img',card['sections'][0]['content_html'])
        self.assertEqual(card['sections'][0]['name'],'In attesa di prodotti')
        self.assertIn('10 bottiglie',card['sections'][0]['text'])
        board=self.client.get('/holiday-orders/api/board').json
        self.assertEqual(len(board['sections']),5)
        card=self.proposal(card).json['card'];self.assertEqual(len(card['sections']),2)
        endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        self.assertEqual(self.client.put(endpoint,json=dict(revision=1,sections={'1':'Perduto'})).status_code,409)
        response=self.client.put(endpoint,json=dict(revision=card['revision'],sections={'1':''}));self.assertEqual(response.status_code,200,response.json)
        self.assertEqual([s['section_id'] for s in response.json['card']['sections']],[4])

    def test_invalid_sections_rollback_card_data(self):
        card=self.create().json['card'];endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        for sections in [[],{'999':'Testo'},{'01':'Testo'},{'0':'Testo'},{'1':123},{'1':'x'*20001}]:
            self.assertEqual(self.client.put(endpoint,json=dict(title='Non salvato',revision=card['revision'],sections=sections)).status_code,400)
        db.session.expire_all();self.assertEqual(db.session.get(HolidayOrderCard,card['id']).title,'Cesto Rossi')
        self.assertEqual(HolidayOrderCardSection.query.count(),0)

    def test_column_configuration_create_rename_reorder_delete_and_stale(self):
        config=self.client.get('/holiday-orders/api/board/columns').json
        rows=config['columns']
        rows[0]['name']='In definizione';rows.reverse();rows.append(dict(id=None,name='Annullati',is_terminal=True))
        saved=self.client.put('/holiday-orders/api/board/columns',json=dict(revision=config['revision'],columns=rows,deleted_ids=[]))
        self.assertEqual(saved.status_code,200,saved.json)
        self.assertEqual([c['name'] for c in saved.json['columns']],['Pronti','In definizione','Annullati'])
        self.assertNotEqual(config['revision'],saved.json['revision'])
        self.assertEqual(self.client.put('/holiday-orders/api/board/columns',json=dict(revision=config['revision'],columns=rows)).status_code,409)
        config=saved.json;deleted=config['columns'][-1]['id']
        response=self.client.put('/holiday-orders/api/board/columns',json=dict(revision=config['revision'],columns=config['columns'][:-1],deleted_ids=[deleted]))
        self.assertEqual(response.status_code,200,response.json);self.assertIsNone(db.session.get(HolidayOrderColumn,deleted))

    def test_occupied_columns_include_archived_orders_and_reject_invalid_config(self):
        self.create(is_archived=True)
        config=self.client.get('/holiday-orders/api/board/columns').json
        self.assertEqual(config['columns'][0]['card_count'],1)
        endpoint='/holiday-orders/api/board/columns';revision=config['revision'];rows=config['columns']
        attempts=[dict(columns=rows[1:],deleted_ids=[1]),dict(columns=rows[1:],deleted_ids=[]),dict(columns=[],deleted_ids=[1,2]),
                  dict(columns=[rows[0],dict(rows[1],name=rows[0]['name'])],deleted_ids=[]),
                  dict(columns=[dict(rows[0],is_terminal='true'),rows[1]],deleted_ids=[]),
                  dict(columns=[dict(rows[0],id=True),rows[1]],deleted_ids=[])]
        for body in attempts:
            response=self.client.put(endpoint,json=dict(revision=revision,**body));self.assertEqual(response.status_code,400,response.json)
        self.assertEqual(self.client.get(endpoint).json['revision'],revision)

    def workflow(self, card, action, **extra):
        if action=='progress' and extra.get('kind')=='delivered' and 'delivery_id' not in extra and card.get('deliveries'):
            extra['delivery_id']=card['deliveries'][0]['id']
        return self.client.post(f"/holiday-orders/api/board/cards/{card['id']}/workflow",json=dict(revision=card['revision'],action=action,**extra))

    def proposal(self, card, kind='proposal', quantity=50, budget='70.00', groups=None):
        if groups is None: groups=[dict(label='Originale',quantity=quantity-card['prepared_count'],products=[dict(code='A',description='Vino A',units='1')])]
        return self.workflow(card,'proposal',kind=kind,quantity=quantity,budget=budget,compositions=groups)

    def approved(self,confirm=True):
        card=self.create(deliveries=[dict(quantity=50,place='Magazzino',method='pickup',requested_date='2026-12-20')]).json['card']
        response=self.proposal(card);self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        response=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']);self.assertEqual(response.status_code,200,response.json)
        card=response.json['card']
        return self.workflow(card,'confirm_supplies').json['card'] if confirm else card

    def test_prototype_replaced_by_proposal_and_multiple_orders_same_customer(self):
        first=self.create().json['card'];second=self.create().json['card']
        self.assertNotEqual(first['id'],second['id'])
        card=self.proposal(first,kind='prototype',quantity=50).json['card']
        prototype=card['proposals'][-1]['id']
        self.assertEqual(self.workflow(card,'approve',proposal_id=prototype).status_code,400)
        self.assertEqual(card['requirements'],[])
        card=self.proposal(card,quantity=60,budget='80.00').json['card']
        response=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']);self.assertEqual(response.status_code,200,response.json)
        card=response.json['card']
        self.assertEqual(card['quantity'],60);self.assertEqual(card['budget'],'80.00')
        self.assertEqual(card['proposals'][0]['status'],'superseded')
        self.assertEqual(card['requirements'][0]['total'],'60')
        self.assertEqual(HolidayOrderCard.query.count(),2)

    def test_partial_shortage_variation_preserves_packed_products_and_counters(self):
        card=self.approved()
        response=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=30);self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        card=self.workflow(card,'progress',kind='delivered',quantity=10).json['card']
        self.assertEqual((card['prepared_count'],card['delivered_count'],card['quantity']),(30,10,50))
        groups=[dict(label='Originale residua',quantity=10,products=[dict(code='A',description='Vino A',units='1')]),
                dict(label='Sostituzione parziale',quantity=10,products=[dict(code='B',description='Vino B',units='2')])]
        card=self.proposal(card,kind='variation',groups=groups).json['card']
        # A draft does not change the approved shopping list.
        self.assertEqual(card['requirements'][0]['total'],'50')
        response=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']);self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        requirements={row['code']:row for row in card['requirements']}
        self.assertEqual(requirements['A']['total'],'40');self.assertEqual(requirements['A']['packed'],'30');self.assertEqual(requirements['A']['remaining'],'10')
        self.assertEqual(requirements['B']['total'],'20');self.assertEqual(requirements['B']['remaining'],'20')
        self.assertEqual(card['prepared_count'],30)
        card=self.workflow(card,'confirm_supplies').json['card']
        for key in ['1','2']:
            response=self.workflow(card,'progress',kind='prepared',composition_key=key,quantity=10);self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        card=self.workflow(card,'progress',kind='delivered',quantity=40).json['card']
        self.assertEqual((card['prepared_count'],card['delivered_count']),(50,50))
        self.assertTrue(all(row['remaining']=='0' for row in card['requirements']))
        self.assertEqual(HolidayOrderProgress.query.count(),5)

    def test_progress_bounds_retries_and_stale_proposal(self):
        card=self.approved();old_revision=card['revision']
        for payload in [dict(kind='prepared',composition_key='1',quantity=51),dict(kind='delivered',quantity=1),dict(kind='prepared',composition_key='missing',quantity=1),dict(kind='prepared',composition_key='1',quantity=True),dict(kind='prepared',composition_key='1',quantity=5,note='x'*1001)]:
            self.assertEqual(self.workflow(card,'progress',**payload).status_code,400)
        self.assertEqual(HolidayOrderProgress.query.count(),0)
        card=self.proposal(card,kind='variation').json['card'];proposal_id=card['proposals'][-1]['id']
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=5).json['card']
        self.assertEqual(self.workflow(card,'approve',proposal_id=proposal_id).status_code,400)
        retry=dict(card,revision=old_revision)
        self.assertEqual(self.workflow(retry,'progress',kind='prepared',composition_key='1',quantity=5).status_code,409)
        self.assertEqual(HolidayOrderProgress.query.count(),1)
        self.assertEqual(self.proposal(card,kind='variation',quantity=4).status_code,400)

    def test_proposal_validation_and_approval_immutability(self):
        card=self.create().json['card']
        self.assertEqual(self.proposal(card,budget='NaN').status_code,400)
        self.assertEqual(self.proposal(card,budget='70.001').status_code,400)
        self.assertEqual(self.proposal(card,quantity=True).status_code,400)
        self.assertEqual(self.proposal(card,groups=[]).status_code,400)
        card=self.proposal(card,groups=[dict(label='Vuota',quantity=50,products=[])]).json['card']
        self.assertEqual(self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).status_code,400)
        card=self.proposal(card).json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        self.assertEqual(self.workflow(card,'approve',proposal_id=card['active_proposal_id']).status_code,400)
        self.assertEqual(self.proposal(card).status_code,400)
        other=self.create().json['card']
        self.assertEqual(self.workflow(other,'approve',proposal_id=card['active_proposal_id']).status_code,400)
        archived=self.client.put(f"/holiday-orders/api/board/cards/{card['id']}",json=dict(revision=card['revision'],is_archived=True)).json['card']
        self.assertEqual(self.workflow(archived,'progress',kind='prepared',composition_key='1',quantity=1).status_code,409)

    def test_fractional_product_quantities_and_persisted_progress(self):
        card=self.create().json['card']
        groups=[dict(label='Prima',quantity=3,products=[dict(code='A',description='Prodotto A',units='0.1')]),
                dict(label='Seconda',quantity=2,products=[dict(code='A',description='Prodotto A',units='0.2')])]
        card=self.proposal(card,quantity=5,groups=groups,budget='70,50').json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        self.assertEqual(card['requirements'][0]['total'],'0.7')
        card=self.workflow(card,'confirm_supplies').json['card']
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=2).json['card']
        db.session.remove()
        saved=self.client.get('/holiday-orders/api/board').json['cards'][0]
        self.assertEqual(saved['prepared_count'],2);self.assertEqual(saved['requirements'][0]['remaining'],'0.5')
        self.assertEqual(saved['budget'],'70.50')

    def test_add_package_appends_to_approved_order_and_preserves_prepared_history(self):
        card=self.approved()
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=10).json['card']
        old_id=card['active_proposal_id'];old_composition=db.session.get(HolidayOrderProposal,old_id).compositions[0]
        response=self.workflow(card,'add_package',mode='scratch',package=dict(label='Nuovo pacco',quantity=5,budget='45.00',
            products=[dict(code='B',description='Torrone',units='2')]),note='Aggiunta cliente')
        self.assertEqual(response.status_code,200,response.json);updated=response.json['card']
        self.assertEqual(updated['id'],card['id']);self.assertEqual(updated['customer'],card['customer'])
        self.assertEqual(updated['quantity'],55);self.assertEqual(updated['prepared_count'],10)
        self.assertEqual(updated['proposals'][-1]['kind'],'variation');self.assertEqual(updated['proposals'][-1]['status'],'approved')
        self.assertEqual(db.session.get(HolidayOrderProposal,old_id).compositions[0],old_composition)
        self.assertEqual(updated['proposals'][-1]['compositions'][-1]['budget'],'45.00')
        self.assertEqual({row['code']:row['total'] for row in updated['requirements']},{'A':'50','B':'10'})
        self.assertIn('Creato da zero',updated['proposals'][-1]['note'])

    def test_add_package_copies_editable_group_from_another_card_without_mutating_source(self):
        source=self.create().json['card']
        source=self.client.put(f"/holiday-orders/api/board/cards/{source['id']}",json=dict(revision=source['revision'],title='Ordine sorgente',customer='Cliente sorgente')).json['card']
        source=self.proposal(source,kind='prototype',quantity=8,groups=[dict(label='Classico',quantity=8,products=[dict(code='A',description='Originale',units='2')])]).json['card']
        source_id=source['proposals'][-1]['id'];source_group=db.session.get(HolidayOrderProposal,source_id).compositions[0]
        target=self.approved();target_id=target['id']
        response=self.workflow(target,'add_package',mode='copy',source_proposal_id=source_id,source_composition_key='1',
            package=dict(label='Modificato',quantity=3,budget='55.00',products=[dict(code='B',description='Sostitutivo',units='1.5')]))
        self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['id'],target_id);self.assertEqual(card['customer'],target['customer']);self.assertEqual(card['quantity'],53)
        self.assertEqual(card['proposals'][-1]['compositions'][-1]['label'],'Modificato')
        self.assertEqual(card['proposals'][-1]['compositions'][-1]['products'][0]['code'],'B')
        self.assertIn(f'#{source_id}',card['proposals'][-1]['note'])
        self.assertEqual(db.session.get(HolidayOrderProposal,source_id).compositions[0],source_group)

    def test_add_package_to_draft_preserves_stage_and_source_api_is_searchable(self):
        source=self.create().json['card']
        source=self.client.put(f"/holiday-orders/api/board/cards/{source['id']}",json=dict(revision=source['revision'],title='Ordine Torrone',customer='Cliente '+chr(201)+'lite')).json['card']
        coffee='caff'+chr(232)
        source=self.proposal(source,kind='proposal',quantity=4,groups=[dict(label='Torrone '+coffee,quantity=4,products=[dict(code='CAF',description='Torrone al '+coffee,units='1')])]).json['card']
        draft=self.create().json['card']
        draft=self.client.put(f"/holiday-orders/api/board/cards/{draft['id']}",json=dict(revision=draft['revision'],title='Ordine embrionale')).json['card']
        draft=self.proposal(draft,kind='prototype',quantity=2).json['card']
        result=self.client.get('/holiday-orders/api/board/package-sources?q='+coffee+'&kind=proposal')
        self.assertEqual(result.status_code,200,result.json);self.assertEqual(len(result.json['sources']),1)
        self.assertNotIn('products',result.json['sources'][0])
        summary=result.json['sources'][0]
        detail=self.client.get(f"/holiday-orders/api/board/package-sources/{summary['proposal_id']}/{summary['composition_key']}")
        self.assertEqual(detail.status_code,200,detail.json);self.assertEqual(detail.json['source']['products'][0]['code'],'CAF')
        response=self.workflow(draft,'add_package',mode='copy',source_proposal_id=summary['proposal_id'],source_composition_key=summary['composition_key'],
            package=dict(label='Caffè personalizzato',quantity=3,budget='70.00',products=[dict(code='CAF2',description='Torrone modificato',units='2')]))
        self.assertEqual(response.status_code,200,response.json);updated=response.json['card']
        self.assertEqual(updated['proposals'][-1]['kind'],'prototype');self.assertEqual(updated['proposals'][0]['status'],'superseded')
        self.assertEqual(updated['quantity'],5);self.assertEqual(updated['active_proposal_id'],None)

    def test_add_package_validation_revision_and_archived_guards(self):
        card=self.approved();payload=dict(mode='scratch',package=dict(label='Nuovo',quantity=1,budget='5',products=[dict(code='',description='X',units='1')]))
        for invalid in [dict(payload,mode='bad'),dict(payload,package=dict(payload['package'],label=' ')),
                        dict(payload,package=dict(payload['package'],quantity=True)),dict(payload,package=dict(payload['package'],products=[])),
                        dict(payload,package=dict(payload['package'],products=[dict(code='',description='X',units='0')]))]:
            self.assertEqual(self.workflow(card,'add_package',**invalid).status_code,400)
        self.assertEqual(HolidayOrderProposal.query.filter_by(card_id=card['id']).count(),1)
        self.assertEqual(self.workflow(dict(card,revision=card['revision']-1),'add_package',**payload).status_code,409)
        archived=self.client.put(f"/holiday-orders/api/board/cards/{card['id']}",json=dict(revision=card['revision'],is_archived=True)).json['card']
        self.assertEqual(self.workflow(archived,'add_package',**payload).status_code,409)

    def change_quantity(self,card,count,direction='add',proposal_id=None,key='1'):
        return self.workflow(card,'quantity',proposal_id=proposal_id or card['active_proposal_id'] or card['proposals'][-1]['id'],composition_key=key,direction=direction,quantity=count)

    def test_quantity_change_versions_approved_order_and_updates_supply_needs(self):
        card=self.approved();original=card['active_proposal_id'];old_revision=card['revision']
        response=self.change_quantity(card,5);self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['quantity'],55);self.assertEqual(card['unassigned_count'],5)
        self.assertNotEqual(card['active_proposal_id'],original)
        self.assertEqual(card['proposals'][0]['quantity'],50);self.assertEqual(card['proposals'][0]['status'],'superseded')
        self.assertEqual(card['requirements'][0]['total'],'55');self.assertEqual(card['supplies'][0]['missing'],'5');self.assertTrue(card['waiting_products'])
        self.assertEqual(self.change_quantity(dict(card,revision=old_revision),5).status_code,409)
        response=self.change_quantity(card,3,'remove');self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['quantity'],52);self.assertEqual(card['supplies'][0]['missing'],'2')
        self.assertIn('55 → 52',card['proposals'][-1]['note'])

    def test_quantity_change_preserves_prepared_and_rejects_assigned_or_excess_reductions(self):
        card=self.approved();card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=20).json['card']
        original=card['active_proposal_id'];source_type=card['proposals'][0]['compositions'][0]['type_key']
        card=self.change_quantity(card,5).json['card']
        self.assertEqual(card['prepared_count'],20);self.assertEqual(card['proposals'][-1]['prepared_base'],20)
        self.assertEqual(card['proposals'][-1]['compositions'][0]['quantity'],35)
        self.assertEqual(card['proposals'][-1]['compositions'][0]['type_key'],source_type)
        self.assertEqual(card['requirements'][0]['packed'],'20');self.assertEqual(card['requirements'][0]['remaining'],'35')
        card=self.change_quantity(card,2,proposal_id=original).json['card']
        self.assertEqual(card['quantity'],57);self.assertEqual(card['prepared_count'],20)
        self.assertEqual(self.change_quantity(card,38,'remove').status_code,400)
        self.assertEqual(self.change_quantity(card,8,'remove').status_code,400)
        self.assertEqual(HolidayOrderProposal.query.count(),3)

    def test_quantity_change_targets_only_selected_type_and_removes_empty_type(self):
        card=self.create().json['card']
        groups=[dict(label='Pacco A',quantity=20,products=[dict(code='A',description='Vino A',units='1')]),dict(label='Pacco B',quantity=30,products=[dict(code='B',description='Vino B',units='2')])]
        card=self.proposal(card,groups=groups).json['card'];card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        card=self.workflow(card,'confirm_supplies').json['card']
        card=self.change_quantity(card,5).json['card']
        self.assertEqual([(g['label'],g['quantity']) for g in card['proposals'][-1]['compositions']],[('Pacco A',25),('Pacco B',30)])
        card=self.change_quantity(card,25,'remove').json['card']
        self.assertEqual(card['quantity'],30);self.assertEqual([g['label'] for g in card['proposals'][-1]['compositions']],['Pacco B'])
        self.assertEqual([(r['code'],r['total']) for r in card['requirements']],[('B','60')])
        self.assertTrue(any(e['action']=='rebase' for e in card['supply_history']))

    def test_quantity_change_can_add_historical_package_with_its_original_budget(self):
        card=self.approved();original=card['active_proposal_id'];card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=5).json['card']
        groups=[dict(label='Pacco nuovo',quantity=45,products=[dict(code='B',description='Vino B',units='1')])]
        card=self.proposal(card,kind='variation',budget='80.00',groups=groups).json['card'];card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        response=self.change_quantity(card,3,proposal_id=original);self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['quantity'],53);self.assertEqual(card['prepared_count'],5)
        self.assertEqual(card['proposals'][-1]['compositions'][1]['budget'],'70.00')
        self.assertEqual(card['proposals'][-1]['compositions'][1]['type_key'],card['proposals'][0]['compositions'][0]['type_key'])
        self.assertEqual({r['code']:r['total'] for r in card['requirements']},{'A':'8','B':'45'})

    def test_quantity_change_on_prototype_preserves_draft_and_validates_requests(self):
        card=self.create().json['card'];card=self.proposal(card,kind='prototype').json['card'];original=card['proposals'][-1]['id']
        response=self.change_quantity(card,5,'remove');self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['quantity'],45);self.assertIsNone(card['active_proposal_id']);self.assertEqual(card['proposals'][-1]['kind'],'prototype')
        self.assertEqual(card['proposals'][0]['quantity'],50);self.assertEqual(card['requirements'],[])
        self.assertEqual(self.change_quantity(card,1,proposal_id=original).status_code,400)
        self.assertEqual(self.change_quantity(card,45,'remove').status_code,400)
        for value in [True,0,-1,1.5,1000001]:self.assertEqual(self.change_quantity(card,value).status_code,400)
        self.assertEqual(self.change_quantity(card,1,proposal_id=999).status_code,400)
        self.assertEqual(self.change_quantity(card,1,key='missing').status_code,400)
        self.assertEqual(self.change_quantity(card,1,direction='other').status_code,400)
        self.assertEqual(HolidayOrderProposal.query.count(),2)

    def test_quantity_change_handles_equivalent_compositions_as_one_package_type(self):
        card=self.create().json['card']
        product=dict(code='A',description='Vino A',units='1')
        groups=[dict(label='Uguale',quantity=10,products=[product]),dict(label='Uguale',quantity=10,products=[product]),dict(label='Altro',quantity=10,products=[dict(code='B',description='Vino B',units='1')])]
        card=self.proposal(card,quantity=30,groups=groups).json['card'];card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        self.assertEqual(card['proposals'][-1]['compositions'][0]['type_key'],card['proposals'][-1]['compositions'][1]['type_key'])
        response=self.change_quantity(card,15,'remove');self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['quantity'],15);self.assertEqual([(g['label'],g['quantity']) for g in card['proposals'][-1]['compositions']],[('Uguale',5),('Altro',10)])

    def test_torrone_shortage_lifecycle_and_automatic_badge(self):
        card=self.create(sections={'1':'Note commerciali da conservare'}).json['card']
        groups=[dict(label='Pacco dipendenti',quantity=1,products=[dict(code='G',description='Torrone gianduia',units='30')])]
        card=self.proposal(card,quantity=1,groups=groups).json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        self.assertTrue(card['waiting_products']);key=card['supplies'][0]['key']
        self.assertEqual(self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=1).status_code,400)
        def move(card,source,target,quantity,**extra):
            response=self.workflow(card,'supply',product_key=key,**{'from':source,'to':target},quantity=str(quantity),**extra)
            self.assertEqual(response.status_code,200,response.json)
            return response.json['card']
        card=move(card,'unverified','available',5)
        card=move(card,'unverified','to_order',25)
        card=move(card,'to_order','incoming',20)
        card=move(card,'to_order','to_replace',5)
        card=move(card,'incoming','arrived',10)
        card=move(card,'incoming','replaced',10,replacement_code='C',replacement_description='Torrone al caffè')
        self.assertTrue(card['waiting_products']);self.assertEqual(card['supplies'][0]['missing'],'5')
        card=move(card,'to_replace','replaced',5,replacement_code='B',replacement_description='Torrone bianco classico')
        self.assertFalse(card['waiting_products']);self.assertEqual(card['supplies'][0]['ready'],'30')
        self.assertFalse(any(s['name']=='In attesa di prodotti' for s in card['badge_sections']))
        self.assertEqual(card['sections'][0]['text'],'Note commerciali da conservare')
        self.assertEqual(len(card['supply_history']),7)
        substitutions=[b for b in card['supplies'][0]['buckets'] if b['status']=='replaced']
        self.assertEqual({b['code']:b['quantity'] for b in substitutions},{'C':'10','B':'5'})
        response=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=1)
        self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['prepared_count'],1);self.assertEqual(card['supplies'][0]['remaining'],'0')
        self.assertEqual(card['supplies'][0]['buckets'],[])
        self.assertEqual({b['code']:b['quantity'] for b in card['supplies'][0]['used_replacements']},{'C':'10','B':'5'})
        packed=HolidayOrderSupplyEvent.query.filter_by(action='packed').one()
        self.assertEqual(len([b for b in packed.before if b['status']=='replaced']),2)
        self.assertEqual(packed.after,[])

    def test_supply_invalid_transfers_rollback_and_partial_preparation(self):
        card=self.approved(confirm=False);key=card['supplies'][0]['key'];revision=card['revision']
        attempts=[dict(product_key='other',**{'from':'unverified','to':'available'},quantity=5),
                  dict(product_key=key,**{'from':'unverified','to':'available'},quantity=51),
                  dict(product_key=key,**{'from':'unverified','to':'replaced'},quantity=1),
                  dict(product_key=key,**{'from':'unverified','to':'available'},quantity='NaN'),
                  dict(product_key=key,**{'from':'unverified','to':'available'},quantity=-1)]
        for payload in attempts:self.assertEqual(self.workflow(card,'supply',**payload).status_code,400)
        self.assertEqual(HolidayOrderSupplyEvent.query.count(),0)
        card=self.workflow(card,'supply',product_key=key,**{'from':'unverified','to':'available'},quantity='5').json['card']
        self.assertEqual(self.workflow(dict(card,revision=revision),'confirm_supplies').status_code,409)
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=5).json['card']
        self.assertEqual(card['prepared_count'],5);self.assertEqual(card['supplies'][0]['missing'],'45')
        self.assertTrue(card['waiting_products'])
        self.assertEqual(self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=1).status_code,400)
        card=self.workflow(card,'confirm_supplies').json['card']
        self.assertFalse(card['waiting_products']);self.assertEqual(card['supplies'][0]['ready'],'45')

    def test_supply_reconciles_quantity_changes_without_losing_ready_products(self):
        card=self.create().json['card'];card=self.proposal(card).json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card'];key=card['supplies'][0]['key']
        for target,quantity in [('available','5'),('to_order','45')]:
            card=self.workflow(card,'supply',product_key=key,**{'from':'unverified','to':target},quantity=quantity).json['card']
        card=self.proposal(card,kind='variation',quantity=30).json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        buckets={b['key']:b['quantity'] for b in card['supplies'][0]['buckets']}
        self.assertEqual(buckets,{'available':'5','to_order':'25'})
        self.assertTrue(any(e['action']=='rebase' for e in card['supply_history']))
        card=self.proposal(card,kind='variation',quantity=60).json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        self.assertEqual(card['supplies'][0]['unverified'],'30')
        self.assertEqual(card['supplies'][0]['ready'],'5')

    def test_split_destinations_and_progress_per_destination(self):
        card=self.create().json['card']
        card=self.proposal(card,quantity=60).json['card']
        card=self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).json['card']
        plans=[dict(quantity=20,package_type_key=card['package_types'][0]['key'],place=place,method=method,requested_date=day) for place,method,day in
               [('Magazzino','pickup','2026-12-18'),('Sede centrale','delivery','2026-12-20'),('Succursale','delivery','2026-12-21')]]
        response=self.client.put(f"/holiday-orders/api/board/cards/{card['id']}",json=dict(revision=card['revision'],deliveries=plans));self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['unassigned_count'],0);self.assertEqual(card['expected_date'],'2026-12-18')
        card=self.workflow(card,'confirm_supplies').json['card']
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=60).json['card']
        for plan in card['deliveries']:
            response=self.workflow(card,'progress',kind='delivered',delivery_id=plan['id'],quantity=20)
            self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['delivered_count'],60)
        self.assertTrue(all(d['delivered_count']==20 for d in card['deliveries']))
        self.assertEqual(self.workflow(card,'progress',kind='delivered',delivery_id=card['deliveries'][0]['id'],quantity=1).status_code,400)
        self.assertTrue(all(e.delivery_id for e in HolidayOrderProgress.query.filter_by(kind='delivered')))

    def test_completion_day_is_persisted_and_cleared_when_order_reopens(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        completed_today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
        card=self.approved()
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=50).json['card']
        card=self.workflow(card,'progress',kind='delivered',delivery_id=card['deliveries'][0]['id'],quantity=50).json['card']
        self.assertEqual(card['completed_on'],completed_today)
        card=self.workflow(card,'add_package',mode='scratch',package=dict(label='Secondo lotto',quantity=2,budget='10.00',
            products=[dict(code='B',description='Prodotto B',units='1')])).json['card']
        self.assertEqual(card['completed_on'],'')

    def test_destination_validation_preserves_historical_deliveries(self):
        card=self.approved();endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        for plans in [[],[dict(quantity=51,place='Sede',method='delivery',requested_date='')],
                      [dict(quantity=20,place='',method='delivery',requested_date='')],
                      [dict(quantity=True,place='Sede',method='delivery',requested_date='')],
                      [dict(id=999,quantity=20,place='Sede',method='pickup',requested_date='')]]:
            if not plans: continue
            self.assertEqual(self.client.put(endpoint,json=dict(revision=card['revision'],deliveries=plans)).status_code,400)
        self.assertEqual(self.workflow(card,'progress',kind='delivered',delivery_id=999,quantity=1).status_code,400)
        card=self.workflow(card,'progress',kind='prepared',composition_key='1',quantity=10).json['card']
        card=self.workflow(card,'progress',kind='delivered',quantity=10).json['card']
        self.assertEqual(self.client.put(endpoint,json=dict(revision=card['revision'],deliveries=[])).status_code,400)
        changed=[dict(card['deliveries'][0],place='Altro luogo')]
        self.assertEqual(self.client.put(endpoint,json=dict(revision=card['revision'],deliveries=changed)).status_code,400)
        changed=[dict(card['deliveries'][0],quantity=5)]
        self.assertEqual(self.client.put(endpoint,json=dict(revision=card['revision'],deliveries=changed)).status_code,400)
        # A smaller approved order must first reconcile its delivery allocations.
        card=self.proposal(card,kind='variation',quantity=40).json['card']
        self.assertEqual(self.workflow(card,'approve',proposal_id=card['proposals'][-1]['id']).status_code,400)

    def test_template_compiles(self):
        root=Path(__file__).resolve().parents[1]/'templates'
        from jinja2 import Environment,FileSystemLoader
        template=Environment(loader=FileSystemLoader(root)).get_template('holiday_orders/board.html')
        self.assertIsNotNone(template)
        from jinja2 import ChoiceLoader,DictLoader
        from html.parser import HTMLParser
        class IdParser(HTMLParser):
            def __init__(self): super().__init__();self.ids=[]
            def handle_starttag(self,tag,attrs):
                self.ids.extend(value for key,value in attrs if key=='id')
        env=Environment(loader=ChoiceLoader([DictLoader({'base.html':'{% block content %}{% endblock %}{% block extra_js %}{% endblock %}'}),FileSystemLoader(root)]))
        rendered=env.get_template('holiday_orders/board.html').render(app_version='test',url_for=lambda endpoint,filename,**kw:filename)
        parser=IdParser();parser.feed(rendered)
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertTrue({'holidayConfigureColumns','holidayColumnsModal','supplierSectionEditor','supplierCardDetails'}.issubset(parser.ids))
        self.assertIn('js/supplier_board_sections.js',rendered)
        self.assertTrue({'holidayGeneralModal','holidayHistoryModal','holidayProposalModal','holidayCustomerResults'}.issubset(parser.ids))
        self.assertTrue({'holidayDeliveryQueue','holidayDeliveryQueueTitle'}.issubset(parser.ids))
        self.assertIn('holiday_delivery_queue.js',rendered)
        # General fields live in their own dialog, not the operational card.
        detail=rendered.split('id="holidayModal"',1)[1].split('id="holidayGeneralModal"',1)[0]
        self.assertNotIn('id="holidayTitle"',detail);self.assertNotIn('id="holidayCustomer"',detail)

    def test_migration_seed_menu_and_downgrade(self):
        path=Path(__file__).resolve().parents[1]/'migrations/versions/z5a6b7c8d9e0_holiday_orders.py'
        spec=importlib.util.spec_from_file_location('holiday_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT)'))
            conn.execute(text("INSERT INTO roles VALUES (10,'office')"))
            conn.execute(text('CREATE TABLE menus (name TEXT, weight INTEGER, minimum_role_id INTEGER, sort_order INTEGER, parent_id INTEGER, route TEXT, is_active BOOLEAN, is_visible BOOLEAN, item_type TEXT, id INTEGER PRIMARY KEY)'))
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM holiday_order_columns')).scalar(),4)
                self.assertEqual(conn.execute(text('SELECT minimum_role_id FROM menus')).scalar(),10)
                module.downgrade()
                self.assertEqual(conn.execute(text('SELECT count(*) FROM menus')).scalar(),0)
        engine.dispose()

    def test_workflow_migration_preserves_existing_card(self):
        folder=Path(__file__).resolve().parents[1]/'migrations/versions'
        modules=[]
        for filename in ['z5a6b7c8d9e0_holiday_orders.py','z6b7c8d9e0f1_holiday_order_workflow.py']:
            spec=importlib.util.spec_from_file_location(filename,folder/filename)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT)'))
            conn.execute(text('CREATE TABLE menus (name TEXT, weight INTEGER, minimum_role_id INTEGER, sort_order INTEGER, parent_id INTEGER, route TEXT, is_active BOOLEAN, is_visible BOOLEAN, item_type TEXT, id INTEGER PRIMARY KEY)'))
            with Operations.context(MigrationContext.configure(conn)):
                modules[0].upgrade()
                conn.execute(text("INSERT INTO holiday_order_cards (column_id,title) VALUES (1,'Preesistente')"))
                modules[1].upgrade()
                self.assertEqual(conn.execute(text('SELECT delivered_count FROM holiday_order_cards')).scalar(),0)
                from sqlalchemy import inspect
                self.assertEqual({c['name'] for c in inspect(conn).get_columns('holiday_order_proposals')},set(HolidayOrderProposal.__table__.columns.keys()))
                modules[1].downgrade()
                self.assertEqual(conn.execute(text('SELECT title FROM holiday_order_cards')).scalar(),'Preesistente')
                modules[0].downgrade()
        engine.dispose()

    def test_section_migration_seeds_columns_without_moving_existing_orders(self):
        folder=Path(__file__).resolve().parents[1]/'migrations/versions'
        modules=[]
        for filename in ['z5a6b7c8d9e0_holiday_orders.py','z7c8d9e0f1a2_holiday_board_sections.py']:
            spec=importlib.util.spec_from_file_location(filename,folder/filename)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT)'))
            conn.execute(text('CREATE TABLE menus (name TEXT, weight INTEGER, minimum_role_id INTEGER, sort_order INTEGER, parent_id INTEGER, route TEXT, is_active BOOLEAN, is_visible BOOLEAN, item_type TEXT, id INTEGER PRIMARY KEY)'))
            with Operations.context(MigrationContext.configure(conn)):
                modules[0].upgrade()
                conn.execute(text("INSERT INTO holiday_order_cards (column_id,title) VALUES (1,'Esistente')"))
                # A manually added definition must be reused, not duplicated.
                conn.execute(text("INSERT INTO holiday_order_columns (name,order_index,is_terminal) VALUES ('In definizione',-1,false)"))
                modules[1].upgrade()
                names=conn.execute(text('SELECT name FROM holiday_order_columns ORDER BY order_index')).scalars().all()
                self.assertEqual(names[0],'In definizione');self.assertEqual(names[-1],'Annullati')
                self.assertEqual(names.count('In definizione'),1)
                self.assertEqual(conn.execute(text('SELECT count(*) FROM holiday_order_sections')).scalar(),5)
                self.assertEqual(conn.execute(text('SELECT column_id FROM holiday_order_cards')).scalar(),1)
                modules[1].downgrade()
                self.assertEqual(conn.execute(text('SELECT title FROM holiday_order_cards')).scalar(),'Esistente')
                self.assertEqual(conn.execute(text('SELECT count(*) FROM holiday_order_columns')).scalar(),6)
                modules[0].downgrade()
        engine.dispose()

    def test_fulfillment_migration_preserves_legacy_date_and_delivery_progress(self):
        folder=Path(__file__).resolve().parents[1]/'migrations/versions';modules=[]
        for filename in ['z5a6b7c8d9e0_holiday_orders.py','z6b7c8d9e0f1_holiday_order_workflow.py','z7c8d9e0f1a2_holiday_board_sections.py','z8d9e0f1a2b3_holiday_fulfillment.py']:
            spec=importlib.util.spec_from_file_location(filename,folder/filename)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT)'))
            conn.execute(text('CREATE TABLE menus (name TEXT, weight INTEGER, minimum_role_id INTEGER, sort_order INTEGER, parent_id INTEGER, route TEXT, is_active BOOLEAN, is_visible BOOLEAN, item_type TEXT, id INTEGER PRIMARY KEY)'))
            with Operations.context(MigrationContext.configure(conn)):
                modules[0].upgrade();modules[1].upgrade();modules[2].upgrade()
                conn.execute(text("INSERT INTO holiday_order_cards (column_id,title,expected_date,delivered_count) VALUES (1,'Preesistente','2026-12-20',7)"))
                conn.execute(text("INSERT INTO holiday_order_progress (card_id,kind,quantity,note,created_at) VALUES (1,'delivered',7,'Storico',CURRENT_TIMESTAMP)"))
                modules[3].upgrade()
                row=conn.execute(text('SELECT quantity,requested_date,delivered_count FROM holiday_order_deliveries')).one()
                self.assertEqual(tuple(row),(7,'2026-12-20',7))
                self.assertIsNone(conn.execute(text('SELECT delivery_id FROM holiday_order_progress')).scalar())
                self.assertEqual(conn.execute(text('SELECT delivered_count FROM holiday_order_cards')).scalar(),7)
                from sqlalchemy import inspect
                for model in [HolidayOrderSupply,HolidayOrderSupplyEvent,HolidayOrderDelivery]:
                    later={'package_type_key','route_board_entry_id'} if model is HolidayOrderDelivery else set()
                    self.assertEqual({c['name'] for c in inspect(conn).get_columns(model.__tablename__)},set(model.__table__.columns.keys())-later)
                modules[3].downgrade()
                self.assertEqual(conn.execute(text('SELECT quantity FROM holiday_order_progress')).scalar(),7)
                self.assertEqual(conn.execute(text('SELECT expected_date FROM holiday_order_cards')).scalar(),'2026-12-20')
        engine.dispose()

    def test_legacy_requested_date_survives_metadata_save_before_allocation(self):
        card=self.create(expected_date='2026-12-19').json['card']
        response=self.client.put(f"/holiday-orders/api/board/cards/{card['id']}",json=dict(revision=card['revision'],notes='Nuova nota',deliveries=[]))
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['card']['expected_date'],'2026-12-19')

    def test_legacy_unknown_delivery_destination_can_be_completed_once(self):
        card=self.approved();row=db.session.get(HolidayOrderDelivery,card['deliveries'][0]['id'])
        row.place='Da definire (consegne pregresse)';row.delivered_count=5
        db.session.get(HolidayOrderCard,card['id']).delivered_count=5;db.session.commit()
        plans=[dict(card['deliveries'][0],place='Sede centrale',method='delivery')]
        endpoint=f"/holiday-orders/api/board/cards/{card['id']}"
        response=self.client.put(endpoint,json=dict(revision=card['revision'],deliveries=plans))
        self.assertEqual(response.status_code,200,response.json);card=response.json['card']
        self.assertEqual(card['deliveries'][0]['delivered_count'],5)
        self.assertEqual(self.client.put(endpoint,json=dict(revision=card['revision'],deliveries=[dict(card['deliveries'][0],place='Altro')])).status_code,400)

    def test_customer_migration_preserves_unlinked_names_and_titles(self):
        folder=Path(__file__).resolve().parents[1]/'migrations/versions';modules=[]
        for filename in ['z5a6b7c8d9e0_holiday_orders.py','z9e0f1a2b3c4_holiday_customer.py']:
            spec=importlib.util.spec_from_file_location(filename,folder/filename);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);modules.append(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT)'))
            conn.execute(text('CREATE TABLE business_registries (id INTEGER PRIMARY KEY)'))
            conn.execute(text('CREATE TABLE menus (name TEXT, weight INTEGER, minimum_role_id INTEGER, sort_order INTEGER, parent_id INTEGER, route TEXT, is_active BOOLEAN, is_visible BOOLEAN, item_type TEXT, id INTEGER PRIMARY KEY)'))
            with Operations.context(MigrationContext.configure(conn)):
                modules[0].upgrade()
                conn.execute(text("INSERT INTO holiday_order_cards (column_id,title,customer) VALUES (1,'Pacchi dipendenti','Nome storico')"))
                modules[1].upgrade()
                row=conn.execute(text('SELECT title,customer,customer_id FROM holiday_order_cards')).one()
                self.assertEqual(tuple(row),('Pacchi dipendenti','Nome storico',None))
                from sqlalchemy import inspect
                self.assertEqual(next(c for c in inspect(conn).get_columns('holiday_order_cards') if c['name']=='customer')['type'].length,255)
                conn.execute(text('UPDATE holiday_order_cards SET customer=:name'),{'name':'X'*255})
                modules[1].downgrade()
                self.assertEqual(len(conn.execute(text('SELECT customer FROM holiday_order_cards')).scalar()),255)
        engine.dispose()

    def test_completion_migration_backfills_fully_delivered_orders(self):
        path=Path(__file__).resolve().parents[1]/'migrations/versions/za1b2c3d4e5f_holiday_order_completion.py'
        spec=importlib.util.spec_from_file_location('holiday_completion_migration',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE holiday_order_cards (id INTEGER PRIMARY KEY, delivered_count INTEGER NOT NULL)'))
            conn.execute(text('CREATE TABLE holiday_order_proposals (id INTEGER PRIMARY KEY, card_id INTEGER, quantity INTEGER, status TEXT, approved_at DATETIME)'))
            conn.execute(text('CREATE TABLE holiday_order_progress (id INTEGER PRIMARY KEY, card_id INTEGER, kind TEXT, created_at DATETIME)'))
            conn.execute(text('INSERT INTO holiday_order_cards VALUES (1,2),(2,1)'))
            conn.execute(text("INSERT INTO holiday_order_proposals VALUES (1,1,2,'approved','2026-11-30 10:00:00'),(2,2,2,'approved','2026-11-30 10:00:00')"))
            conn.execute(text("INSERT INTO holiday_order_progress VALUES (1,1,'delivered','2026-12-01 16:30:00'),(2,2,'delivered','2026-12-01 12:00:00')"))
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                self.assertEqual(conn.execute(text('SELECT completed_on FROM holiday_order_cards WHERE id=1')).scalar(),'2026-12-01')
                self.assertIsNone(conn.execute(text('SELECT completed_on FROM holiday_order_cards WHERE id=2')).scalar())
                module.downgrade()
        engine.dispose()
