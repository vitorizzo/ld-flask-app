"""Independent, manually managed holiday orders board."""
from datetime import date
from flask import Blueprint, jsonify, render_template, request
from extensions import db
from models import HolidayOrderCard, HolidayOrderColumn
from tools.role_required import role_required

holiday_orders_bp = Blueprint('holiday_orders', __name__)


def card_data(card):
    return dict(id=card.id, column_id=card.column_id, title=card.title, customer=card.customer,
                phone=card.phone, holiday=card.holiday, reference=card.reference,
                expected_date=card.expected_date.isoformat() if card.expected_date else '',
                order_text=card.order_text, notes=card.notes, is_archived=card.is_archived,
                revision=card.revision)


@holiday_orders_bp.get('/board')
@role_required('office')
def board():
    return render_template('holiday_orders/board.html')


@holiday_orders_bp.get('/api/board')
@role_required('office')
def board_data():
    columns = HolidayOrderColumn.query.order_by(HolidayOrderColumn.order_index, HolidayOrderColumn.id).all()
    query = HolidayOrderCard.query
    if request.args.get('archived') != '1': query = query.filter_by(is_archived=False)
    cards = query.order_by(HolidayOrderCard.expected_date.asc().nullslast(), HolidayOrderCard.id.desc()).all()
    return jsonify(ok=True, columns=[dict(id=c.id, name=c.name, is_terminal=c.is_terminal) for c in columns],
                   cards=[card_data(card) for card in cards])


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
    try:
        values = {}
        for field, maximum in [('title',200), ('customer',200), ('phone',80), ('holiday',100),
                               ('reference',160), ('order_text',40000), ('notes',40000)]:
            value = payload.get(field, getattr(card, field) or '')
            if not isinstance(value, str) or len(value) > maximum:
                raise ValueError('Testo non valido o troppo lungo.')
            values[field] = value.strip()
        if not values['title']: raise ValueError('Inserisci il titolo della scheda.')
        column_id = payload.get('column_id', card.column_id)
        if type(column_id) is not int or db.session.get(HolidayOrderColumn, column_id) is None:
            raise ValueError('Seleziona una colonna valida.')
        expected = payload.get('expected_date', card.expected_date.isoformat() if card.expected_date else '')
        if not isinstance(expected, str): raise ValueError('Data non valida.')
        try: expected_date = date.fromisoformat(expected) if expected else None
        except ValueError: raise ValueError('Data non valida.')
        archived = payload.get('is_archived', card.is_archived or False)
        if type(archived) is not bool: raise ValueError('Archiviazione non valida.')
    except ValueError as exc:
        db.session.rollback()
        return jsonify(ok=False, error=str(exc)), 400
    for field, value in values.items(): setattr(card, field, value)
    card.column_id = column_id; card.expected_date = expected_date; card.is_archived = archived
    card.revision = card.revision + 1 if card_id else 1
    db.session.add(card); db.session.commit()
    return jsonify(ok=True, card=card_data(card)), 200 if card_id else 201
