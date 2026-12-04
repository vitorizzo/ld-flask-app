"""Independent, manually managed holiday orders board."""
from datetime import date, datetime
from flask import Blueprint, current_app, jsonify, render_template, request
from extensions import db
from models import (HolidayOrderCard, HolidayOrderColumn, HolidayOrderSection, HolidayOrderCardSection,
                    BusinessRegistry, DeliveryRoute, DeliveryRouteCustomer, RouteOrderBoardEntry, SlackOrderEvent)
from sqlalchemy.exc import IntegrityError
from tools.supplier_board_sections import rich_text
from tools.holiday_board_config import column_revision, validate_columns, section_texts
from tools.holiday_fulfillment import save_deliveries, delivery_data, supply_data, move_supply, confirm_all_supplies, package_types
from html import escape
from decimal import Decimal
from copy import deepcopy
from tools.role_required import role_required
from tools.holiday_orders import (prepared_count, active_proposal, proposal_data, create_proposal,
                                  approve_proposal, record_progress, requirements, adjust_quantity, add_package)
from tools.holiday_order_sources import find_sources, get_source
from tools.board_card_history import record as record_history, history_response
from models import BoardCardEvent

holiday_orders_bp = Blueprint('holiday_orders', __name__)


def history_snapshot(card):
    if not card.id:return {}
    data=card_data(card,include_routes=False)
    names={'title':'Titolo','customer':'Cliente','customer_id':'Collegamento cliente','phone':'Recapito',
           'holiday':'Festività','reference':'Riferimento','order_text':'Testo ordine','notes':'Note',
           'is_archived':'Archiviata','proposals':'Proposte e composizioni','quantity':'Quantità pacchi',
           'prepared_count':'Pacchi preparati','delivered_count':'Pacchi consegnati','completed_on':'Completamento',
           'deliveries':'Destinazioni','supplies':'Disponibilità prodotti'}
    result={label:data[key] for key,label in names.items()}
    column=db.session.get(HolidayOrderColumn,card.column_id)
    result['Colonna']=column.name if column else None
    result['Sezioni']={row['name']:row['text'] for row in data['sections']}
    return deepcopy(result)


@holiday_orders_bp.get('/api/board/cards/<int:card_id>/history')
@role_required('office')
def card_history(card_id):
    if db.session.query(HolidayOrderCard.id).filter_by(id=card_id).first() is None and not BoardCardEvent.query.filter_by(board='holiday',card_id=card_id).first():
        return jsonify(ok=False,error='Scheda non trovata.'),404
    return history_response('holiday',[card_id])


def card_data(card,waiting_category=None,customer_names=None,include_routes=True):
    active = active_proposal(card)
    latest = active or (card.proposals[-1] if card.proposals else None)
    supplies=supply_data(card)
    waiting=bool(active and any(Decimal(row['missing'])>0 for row in supplies))
    sections=[dict(section_id=s.section_id,name=s.section.name,code=s.section.code,content_html=rich_text(s.content_html)[0],text=rich_text(s.content_html)[1])
              for s in sorted(card.sections,key=lambda s:(s.section.order_index,s.section_id))]
    badges=[dict(s) for s in sections if s['code']!='waiting_products']
    if waiting:
        category=waiting_category if waiting_category is not None else HolidayOrderSection.query.filter_by(code='waiting_products').first()
        if category:
            summary='\n'.join(f"{row['description']}: {row['missing']} pezzi mancanti o da verificare" for row in supplies if Decimal(row['missing'])>0)
            manual=next((s for s in sections if s['section_id']==category.id),None)
            badges.insert(0,dict(section_id=category.id,name=category.name,text=summary,
                content_html='<p>'+escape(summary).replace('\n','<br>')+'</p>'+(manual['content_html'] if manual else '')))
    dates=[d.requested_date for d in card.deliveries if d.requested_date]
    requested=min(dates) if dates else card.expected_date
    if customer_names is None:
        linked=db.session.query(BusinessRegistry.display_name,BusinessRegistry.source_code).filter_by(id=card.customer_id).first() if card.customer_id else None
    else: linked=customer_names.get(card.customer_id)
    delivery_routes=[]
    if include_routes and any(d.method=='delivery' and not d.route_board_entry_id for d in card.deliveries):
        associated=set(db.session.query(DeliveryRouteCustomer.route_id)
            .filter(DeliveryRouteCustomer.registry_id==card.customer_id,DeliveryRouteCustomer.is_active.is_(True)).all()) if card.customer_id else set()
        associated={row[0] for row in associated}
        delivery_routes=[dict(id=route.id,name=route.name,customer_associated=route.id in associated)
            for route in DeliveryRoute.query.filter(DeliveryRoute.is_active.is_(True),
                DeliveryRoute.slack_channel_id.isnot(None),~DeliveryRoute.slack_channel_id.startswith('manual-'))
                .order_by(DeliveryRoute.name.asc()).all()]
    return dict(id=card.id, column_id=card.column_id, title=card.title, customer=linked[0] if linked else card.customer,
                customer_id=card.customer_id,customer_code=linked[1] if linked else '',
                phone=card.phone, holiday=card.holiday, reference=card.reference,
                expected_date=requested.isoformat() if requested else '',
                deliveries=[delivery_data(d) for d in card.deliveries],
                package_types=package_types(card),
                delivery_routes=delivery_routes,
                unassigned_count=max(0,(latest.quantity if latest else 0)-sum(d.quantity for d in card.deliveries)),
                waiting_products=waiting,supplies=supplies,badge_sections=badges,
                supply_history=[dict(id=e.id,product_key=e.product_key,action=e.action,message=e.message,created_at=e.created_at.isoformat()) for e in reversed(card.supply_events)],
                order_text=card.order_text, notes=card.notes, is_archived=card.is_archived,
                revision=card.revision, quantity=latest.quantity if latest else 0,
                budget=str(latest.budget) if latest else None,
                prepared_count=prepared_count(card), delivered_count=card.delivered_count,
                completed_on=card.completed_on.isoformat() if card.completed_on else '',
                active_proposal_id=active.id if active else None,
                proposals=[proposal_data(p) for p in card.proposals], requirements=requirements(card),
                sections=sections)


@holiday_orders_bp.get('/board')
@role_required('office')
def board():
    return render_template('holiday_orders/board.html')


@holiday_orders_bp.post('/api/board/cards/<int:card_id>/deliveries/<int:delivery_id>/dispatch')
@role_required('office')
def dispatch_delivery(card_id,delivery_id):
    data=request.get_json(silent=True) or {}
    card=HolidayOrderCard.query.filter_by(id=card_id).with_for_update().first_or_404()
    delivery=next((row for row in card.deliveries if row.id==delivery_id),None)
    if delivery is None: return jsonify(ok=False,error='Destinazione non appartenente alla scheda.'),404
    was_already_linked=bool(delivery.route_board_entry_id)
    if card.is_archived: return jsonify(ok=False,error='Ripristina l’ordine prima di metterlo in consegna.'),409
    if delivery.method!='delivery': return jsonify(ok=False,error='Il ritiro in magazzino non va inserito nella bacheca consegne.'),400
    if not card.customer_id:
        return jsonify(ok=False,error='Collega prima la scheda a un cliente dell’anagrafica.'),400
    customer=BusinessRegistry.query.filter_by(id=card.customer_id,kind='customer',is_active=True).first()
    if not customer: return jsonify(ok=False,error='Il cliente collegato non è attivo nell’anagrafica.'),400
    entry=RouteOrderBoardEntry.query.filter_by(id=delivery.route_board_entry_id).first() if delivery.route_board_entry_id else None
    if was_already_linked and entry is None:
        return jsonify(ok=False,error='La scheda collegata alla destinazione non è più presente in Plancia.'),409
    if entry and entry.sent_at and entry.slack_message_ts:
        return jsonify(ok=True,already_added=True,published=True,entry_id=entry.id,card=card_data(card))
    route=entry.route if entry else DeliveryRoute.query.filter_by(id=data.get('route_id'),is_active=True).first()
    if not route: return jsonify(ok=False,error='Scegli un giro attivo.'),400
    channel_id=(route.slack_channel_id or '').strip()
    if not channel_id or channel_id.startswith('manual-'):
        return jsonify(ok=False,error='Il giro scelto non ha un canale Slack configurato per pubblicare nella Bacheca.'),400
    bot_token=current_app.config.get('SLACK_BOT_TOKEN','') or ''
    if not bot_token:
        return jsonify(ok=False,error='SLACK_BOT_TOKEN mancante: la destinazione non è stata pubblicata.'),503
    appended_detail=None
    before=history_snapshot(card)
    if not entry:
        from routes.route_orders import _next_delivery_dt
        planned=datetime.combine(delivery.requested_date,route.default_time) if delivery.requested_date else _next_delivery_dt(route)
        board_date=planned.date()
        entry=RouteOrderBoardEntry.query.filter_by(route_id=route.id,registry_id=card.customer_id,board_date=board_date).first()
        if not entry:
            entry=RouteOrderBoardEntry(route_id=route.id,registry_id=card.customer_id,board_date=board_date,
                planned_delivery_at=planned,status='ordine_fatto')
            db.session.add(entry);db.session.flush()
        package_type=next((item['label'] for item in package_types(card) if item['key']==delivery.package_type_key),'Pacchi')
        detail=[f"ORDINE FESTIVITA: {card.title}",f"Giro di consegna: {route.name}"]
        if not DeliveryRouteCustomer.query.filter_by(route_id=route.id,registry_id=card.customer_id,is_active=True).first():
            detail.append('Inserimento estemporaneo: il cliente non appartiene stabilmente a questo giro.')
        if card.holiday: detail.append(f"Festivita: {card.holiday}")
        if card.reference: detail.append(f"Riferimento: {card.reference}")
        detail.extend([f"Cliente: {customer.display_name or customer.legal_name or customer.source_code}",
            f"Pacchi da consegnare: {delivery.quantity} x {package_type}",f"Luogo: {delivery.place}",
            f"Data consegna richiesta: {delivery.requested_date.strftime('%d/%m/%Y') if delivery.requested_date else 'da concordare'}"])
        if card.phone: detail.append(f"Recapito: {card.phone}")
        if card.order_text: detail.append(f"Dettagli ordine: {card.order_text}")
        appended_detail='\n'.join(detail)
        entry.order_note='\n\n'.join(part for part in (entry.order_note,appended_detail) if part)
        delivery.route_board_entry_id=entry.id
        card.revision+=1
        record_history('holiday',card,'Destinazione inserita in Plancia',before,history_snapshot(card))
        db.session.commit()

    before=history_snapshot(card)
    from routes.route_orders import (_add_attachment_event, _ensure_slack_order,
        _format_order_message, _format_slack_message)
    from tools.order_attachments import post_order_message
    from tools.slack_api import SlackAPI, SlackAPIConfig
    api=SlackAPI(SlackAPIConfig(bot_token=bot_token))
    try:
        message=(_format_order_message(customer.display_name or customer.legal_name or customer.source_code,
            appended_detail,entry.planned_delivery_at) if entry.sent_at and appended_detail
            else _format_slack_message(customer,entry))
        if entry.sent_at and entry.slack_thread_ts:
            response=api.post_message(channel_id,message,thread_ts=entry.slack_thread_ts)
        else:
            response=post_order_message(api,channel_id,message,entry.order_attachments or [])
    except Exception as exc:
        return jsonify(ok=True,published=False,draft=True,warning=f"La scheda è in Plancia ma non è stata pubblicata in Bacheca: {exc}",entry_id=entry.id,card=card_data(card))
    ts=response.get('ts') or (response.get('message') or {}).get('ts')
    if not ts:
        return jsonify(ok=True,published=False,draft=True,warning='La scheda è in Plancia ma Slack non ha restituito il riferimento del messaggio.',entry_id=entry.id,card=card_data(card))
    if not (entry.sent_at and entry.slack_message_ts):
        entry.slack_channel_id=channel_id
        entry.slack_message_ts=ts
        entry.slack_thread_ts=ts
        entry.sent_at=datetime.utcnow()
    order=_ensure_slack_order(entry,'acquisito')
    order.raw_text=_format_slack_message(customer,entry)
    if entry.sent_at and entry.slack_thread_ts!=ts:
        db.session.add(SlackOrderEvent(order_id=order.id,type='append_text',payload={'text':message,'via':'holiday_package_dispatch'}))
    _add_attachment_event(order,entry.order_attachments or [],via='holiday_package_dispatch')
    record_history('holiday',card,'Consegna pubblicata in Bacheca',before,history_snapshot(card))
    db.session.commit()
    try:
        from tools.push_notifications import send_order_push_to_staff
        send_order_push_to_staff(order,title='Nuovo ordine giro',body=customer.display_name or customer.legal_name or customer.source_code)
    except Exception:
        pass
    return jsonify(ok=True,already_added=was_already_linked,was_draft=was_already_linked,published=True,entry_id=entry.id,card=card_data(card))


@holiday_orders_bp.get('/api/board')
@role_required('office')
def board_data():
    columns = HolidayOrderColumn.query.order_by(HolidayOrderColumn.order_index, HolidayOrderColumn.id).all()
    query = HolidayOrderCard.query
    if request.args.get('archived') != '1': query = query.filter_by(is_archived=False)
    cards = query.order_by(HolidayOrderCard.expected_date.asc().nullslast(), HolidayOrderCard.id.desc()).all()
    categories=HolidayOrderSection.query.order_by(HolidayOrderSection.order_index,HolidayOrderSection.id).all()
    waiting_category=next((s for s in categories if s.code=='waiting_products'),False)
    customer_ids={c.customer_id for c in cards if c.customer_id}
    customer_names={i:(name,code) for i,name,code in db.session.query(BusinessRegistry.id,BusinessRegistry.display_name,BusinessRegistry.source_code).filter(BusinessRegistry.id.in_(customer_ids)).all()} if customer_ids else {}
    serialized=[card_data(card,waiting_category,customer_names) for card in cards]
    serialized.sort(key=lambda card:(card['expected_date'] or '9999-12-31',-card['id']))
    return jsonify(ok=True, columns=[dict(id=c.id, name=c.name, is_terminal=c.is_terminal) for c in columns],
                   cards=serialized,
                   sections=[dict(id=s.id,name=s.name,order_index=s.order_index) for s in categories])


@holiday_orders_bp.post('/api/board/cards')
@holiday_orders_bp.put('/api/board/cards/<int:card_id>')
@role_required('office')
def save_card(card_id=None):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict): return jsonify(ok=False, error='Dati scheda non validi.'), 400
    card = HolidayOrderCard.query.filter_by(id=card_id).with_for_update().first() if card_id else HolidayOrderCard()
    if card_id and card is None: return jsonify(ok=False, error='Scheda non trovata.'), 404
    if card_id and (type(payload.get('revision')) is not int or payload['revision'] != card.revision):
        return jsonify(ok=False, error='La scheda è cambiata. Aggiorna la bacheca e riaprila.'), 409
    before=history_snapshot(card) if card_id else {}
    try:
        texts = section_texts(payload)
        values = {}
        for field, maximum in [('title',200), ('customer',255), ('phone',80), ('holiday',100),
                               ('reference',160), ('order_text',40000), ('notes',40000)]:
            value = payload.get(field, getattr(card, field) or '')
            if not isinstance(value, str) or len(value) > maximum:
                raise ValueError('Testo non valido o troppo lungo.')
            values[field] = value.strip()
        if not values['title']: raise ValueError('Inserisci il titolo della scheda.')
        customer_id=payload.get('customer_id',card.customer_id)
        if customer_id is not None:
            if type(customer_id) is not int: raise ValueError('Seleziona un cliente valido della Rubrica.')
            customer=db.session.query(BusinessRegistry.display_name,BusinessRegistry.is_active).filter_by(id=customer_id,kind='customer').first()
            if customer is None or (not customer[1] and customer_id!=card.customer_id):
                raise ValueError('Seleziona un cliente attivo della Rubrica.')
            values['customer']=customer[0]
        elif 'customer_id' in payload and values['customer'] and not (card_id and card.customer_id is None and values['customer']==card.customer):
            raise ValueError('Seleziona il cliente dai risultati della ricerca.')
        column_id = payload.get('column_id', card.column_id)
        if type(column_id) is not int or HolidayOrderColumn.query.filter_by(id=column_id).with_for_update(read=True).first() is None:
            raise ValueError('Seleziona una colonna valida.')
        expected = payload.get('expected_date', card.expected_date.isoformat() if card.expected_date else '')
        if not isinstance(expected, str): raise ValueError('Data non valida.')
        try: expected_date = date.fromisoformat(expected) if expected else None
        except ValueError: raise ValueError('Data non valida.')
        archived = payload.get('is_archived', card.is_archived or False)
        if type(archived) is not bool: raise ValueError('Archiviazione non valida.')
        save_deliveries(card,payload)
        if 'deliveries' in payload:
            expected_date=card.expected_date
    except ValueError as exc:
        db.session.rollback()
        return jsonify(ok=False, error=str(exc)), 400
    for field, value in values.items(): setattr(card, field, value)
    card.customer_id=customer_id
    if texts is not None:
        existing={s.section_id:s for s in card.sections}
        for section_id,content in texts.items():
            section=existing.get(section_id)
            if not content:
                if section: card.sections.remove(section)
            elif section: section.content_html=content
            else: card.sections.append(HolidayOrderCardSection(section_id=section_id,content_html=content))
    card.column_id = column_id; card.expected_date = expected_date; card.is_archived = archived
    card.revision = card.revision + 1 if card_id else 1
    db.session.add(card); db.session.flush()
    record_history('holiday',card,'Scheda modificata' if card_id else 'Scheda creata',before,history_snapshot(card))
    db.session.commit()
    return jsonify(ok=True, card=card_data(card)), 200 if card_id else 201


@holiday_orders_bp.get('/api/board/package-sources')
@role_required('office')
def package_sources():
    try: sources=find_sources(request.args.get('q',''),request.args.get('kind',''))
    except ValueError as exc: return jsonify(ok=False,error=str(exc)),400
    return jsonify(ok=True,sources=sources)


@holiday_orders_bp.get('/api/board/package-sources/<int:proposal_id>/<composition_key>')
@role_required('office')
def package_source(proposal_id,composition_key):
    source=get_source(proposal_id,composition_key)
    if source is None:return jsonify(ok=False,error='Prototipo/proposta non disponibile.'),404
    return jsonify(ok=True,source=source)


def columns_data(columns):
    counts=dict(db.session.query(HolidayOrderCard.column_id,db.func.count(HolidayOrderCard.id)).group_by(HolidayOrderCard.column_id).all())
    return dict(ok=True,revision=column_revision(columns),columns=[dict(id=c.id,name=c.name,is_terminal=c.is_terminal,card_count=counts.get(c.id,0))
        for c in sorted(columns,key=lambda c:(c.order_index,c.id))])


@holiday_orders_bp.route('/api/board/columns',methods=['GET','PUT'])
@role_required('office')
def configure_columns():
    columns=HolidayOrderColumn.query.order_by(HolidayOrderColumn.id)
    if request.method=='GET': return jsonify(columns_data(columns.all()))
    payload=request.get_json(silent=True)
    if not isinstance(payload,dict): return jsonify(ok=False,error='Configurazione non valida.'),400
    columns=columns.with_for_update().all()
    # Re-read after the first row lock: include columns inserted by a writer
    # that committed while this request was waiting for the shared board lock.
    columns=HolidayOrderColumn.query.order_by(HolidayOrderColumn.id).populate_existing().with_for_update().all()
    if payload.get('revision')!=column_revision(columns):
        return jsonify(ok=False,error='Le colonne sono cambiate. Riapri la configurazione.'),409
    occupied={value for value, in db.session.query(HolidayOrderCard.column_id).distinct()}
    try:
        rows,deleted=validate_columns(payload,columns,occupied)
        existing={c.id:c for c in columns}
        for row in rows:
            column=existing[row['id']] if row['id'] is not None else HolidayOrderColumn()
            if column.id and (column.name!=row['name'] or column.is_terminal!=row['is_terminal'] or column.order_index!=row['order_index']):
                for card in HolidayOrderCard.query.filter_by(column_id=column.id).all():
                    record_history('holiday',card,'Configurazione colonna modificata',
                        {'Colonna':dict(nome=column.name,finale=column.is_terminal,ordine=column.order_index)},
                        {'Colonna':dict(nome=row['name'],finale=row['is_terminal'],ordine=row['order_index'])})
            column.name=row['name'];column.order_index=row['order_index'];column.is_terminal=row['is_terminal'];db.session.add(column)
        for column_id in deleted: db.session.delete(existing[column_id])
        db.session.commit()
    except ValueError as exc:
        db.session.rollback();return jsonify(ok=False,error=str(exc)),400
    except IntegrityError:
        db.session.rollback();return jsonify(ok=False,error='Le colonne o gli ordini sono cambiati. Aggiorna la configurazione.'),409
    return jsonify(columns_data(HolidayOrderColumn.query.all()))


@holiday_orders_bp.post('/api/board/cards/<int:card_id>/workflow')
@role_required('office')
def workflow(card_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict): return jsonify(ok=False,error='Dati non validi.'),400
    card = HolidayOrderCard.query.filter_by(id=card_id).with_for_update().first()
    if card is None: return jsonify(ok=False,error='Scheda non trovata.'),404
    if type(payload.get('revision')) is not int or payload['revision'] != card.revision:
        return jsonify(ok=False,error='La scheda è cambiata. Aggiorna la bacheca e riaprila.'),409
    if card.is_archived: return jsonify(ok=False,error='Ripristina la scheda prima di procedere.'),409
    before=history_snapshot(card)
    try:
        action = payload.get('action')
        if action == 'proposal': create_proposal(card, payload)
        elif action == 'approve':
            if type(payload.get('proposal_id')) is not int: raise ValueError('Seleziona la proposta.')
            approve_proposal(card, payload['proposal_id'])
        elif action == 'progress': record_progress(card, payload)
        elif action == 'supply': move_supply(card,payload)
        elif action == 'confirm_supplies': confirm_all_supplies(card)
        elif action == 'quantity': adjust_quantity(card,payload)
        elif action == 'add_package': add_package(card,payload)
        else: raise ValueError('Operazione non valida.')
        card.revision += 1
        db.session.flush()
        labels={'proposal':'Versione proposta creata','approve':'Proposta approvata',
                'progress':'Preparazione registrata' if payload.get('kind')=='prepared' else 'Consegna registrata','supply':'Passaggio prodotti registrato',
                'confirm_supplies':'Disponibilità prodotti confermata','quantity':'Quantità pacchi modificata',
                'add_package':'Pacco aggiunto'}
        after=history_snapshot(card)
        note=payload.get('note')
        if action=='progress' and isinstance(note,str) and note.strip():after['Nota avanzamento']=note.strip()
        record_history('holiday',card,labels[action],before,after)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify(ok=False,error=str(exc)),400
    return jsonify(ok=True,card=card_data(card))
