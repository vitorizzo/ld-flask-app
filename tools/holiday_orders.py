"""Proposal snapshots and quantities for holiday orders; no warehouse mutations."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from models import HolidayOrderProposal, HolidayOrderProgress
from extensions import db


def prepared_count(card):
    return sum(sum((p.prepared or {}).values()) for p in card.proposals)


def active_proposal(card):
    return next((p for p in reversed(card.proposals) if p.status == 'approved'), None)


def proposal_data(p):
    return dict(id=p.id, kind=p.kind, status=p.status, quantity=p.quantity, budget=str(p.budget),
                note=p.note, prepared_base=p.prepared_base, compositions=p.compositions,
                prepared=p.prepared or {}, created_at=p.created_at.isoformat(),
                approved_at=p.approved_at.isoformat() if p.approved_at else None)


def integer(value, minimum=0, maximum=1000000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f'Inserisci un numero intero tra {minimum} e {maximum}.')
    return value


def decimal_text(value, maximum='1000000', places=3):
    if isinstance(value, bool): raise ValueError('Importo o quantità non validi.')
    try: result = Decimal(str(value).replace(',', '.'))
    except (InvalidOperation, ValueError): raise ValueError('Importo o quantità non validi.')
    if not result.is_finite() or result < 0 or result > Decimal(maximum) or result != result.quantize(Decimal(10) ** -places):
        raise ValueError('Importo o quantità non validi o con troppe cifre decimali.')
    return result


def short_text(value, maximum, required=False):
    if not isinstance(value, str) or len(value) > maximum or (required and not value.strip()):
        raise ValueError('Descrizione mancante, non valida o troppo lunga.')
    return value.strip()


def create_proposal(card, payload):
    kind = payload.get('kind')
    if kind not in ('prototype', 'proposal', 'variation'): raise ValueError('Tipo proposta non valido.')
    active = active_proposal(card)
    if kind == 'variation' and not active: raise ValueError('La variazione richiede una proposta approvata.')
    if active and kind != 'variation': raise ValueError('Per modificare un ordine approvato crea una variazione.')
    prepared = prepared_count(card)
    quantity = integer(payload.get('quantity'), max(1, prepared))
    budget = decimal_text(payload.get('budget'), maximum='9999999999.99', places=2)
    groups = payload.get('compositions')
    if not isinstance(groups, list) or len(groups) > 30: raise ValueError('Composizioni non valide (massimo 30).')
    normalized = []
    for index, group in enumerate(groups):
        if not isinstance(group, dict): raise ValueError('Composizione non valida.')
        count = integer(group.get('quantity'), 1)
        products = group.get('products', [])
        if not isinstance(products, list) or len(products) > 100: raise ValueError('Prodotti non validi (massimo 100 per composizione).')
        rows = []
        for item in products:
            if not isinstance(item, dict): raise ValueError('Prodotto non valido.')
            units = decimal_text(item.get('units'))
            if units <= 0: raise ValueError('La quantità per confezione deve essere positiva.')
            rows.append(dict(code=short_text(item.get('code', ''), 80),
                description=short_text(item.get('description'), 300, True), units=str(units)))
        normalized.append(dict(key=str(index+1), label=short_text(group.get('label', ''), 100) or f'Composizione {index+1}', quantity=count, products=rows))
    if sum(group['quantity'] for group in normalized) != quantity - prepared:
        raise ValueError(f'Le composizioni devono coprire le {quantity-prepared} confezioni ancora da preparare.')
    row = HolidayOrderProposal(card_id=card.id, kind=kind, status='draft', quantity=quantity, budget=budget,
        note=short_text(payload.get('note', ''), 5000), prepared_base=prepared, compositions=normalized, prepared={})
    card.proposals.append(row)
    return row


def approve_proposal(card, proposal_id):
    proposal = next((p for p in card.proposals if p.id == proposal_id), None)
    if proposal is None: raise ValueError('Proposta non appartenente a questo ordine.')
    if proposal.status != 'draft' or proposal.kind == 'prototype':
        raise ValueError('Approva una proposta o una variazione ancora in bozza.')
    if prepared_count(card) != proposal.prepared_base:
        raise ValueError('La preparazione è avanzata: crea una nuova proposta per le quantità residue aggiornate.')
    if any(not group['products'] for group in proposal.compositions):
        raise ValueError('Inserisci i prodotti di ogni composizione prima di approvarla.')
    if sum(row.quantity for row in card.deliveries)>proposal.quantity:
        raise ValueError('Le destinazioni superano la nuova quantità: aggiorna prima le consegne e i ritiri.')
    for row in card.proposals:
        if row.id != proposal.id and row.status in ('approved', 'draft'): row.status = 'superseded'
    proposal.status = 'approved'; proposal.approved_at = datetime.utcnow()
    from tools.holiday_fulfillment import reconcile_supplies
    reconcile_supplies(card)


def record_progress(card, payload):
    active = active_proposal(card)
    if not active: raise ValueError('Approva prima una proposta cliente.')
    count = integer(payload.get('quantity'), 1)
    kind = payload.get('kind'); key = None; delivery = None
    if kind == 'prepared':
        key = payload.get('composition_key')
        group = next((g for g in active.compositions if g['key'] == key), None)
        if group is None: raise ValueError('Seleziona una composizione della proposta approvata.')
        previous = (active.prepared or {}).get(key, 0)
        if previous + count > group['quantity']: raise ValueError('Superi le confezioni previste per questa composizione.')
        from tools.holiday_fulfillment import consume_supplies
        consume_supplies(card,group,count)
        active.prepared = dict(active.prepared or {}, **{key: previous+count})
    elif kind == 'delivered':
        delivery_id=payload.get('delivery_id')
        if type(delivery_id) is not int: raise ValueError('Seleziona la destinazione di consegna o ritiro.')
        delivery=next((row for row in card.deliveries if row.id==delivery_id),None)
        if delivery is None: raise ValueError('Destinazione non appartenente a questo ordine.')
        if delivery.delivered_count+count>delivery.quantity: raise ValueError('Superi le confezioni previste per questa destinazione.')
        if card.delivered_count + count > prepared_count(card): raise ValueError('Non puoi consegnare più confezioni di quelle preparate.')
        delivery.delivered_count += count
        card.delivered_count += count
    else: raise ValueError('Avanzamento non valido.')
    db.session.add(HolidayOrderProgress(card_id=card.id, proposal_id=active.id, composition_key=key,delivery_id=delivery.id if delivery else None,
        kind=kind, quantity=count, note=short_text(payload.get('note', ''), 1000)))


def requirements(card):
    """Preserve products already packed; recalculate only the approved remainder."""
    active = active_proposal(card)
    totals = {}
    for proposal in card.proposals:
        for group in proposal.compositions:
            packed = (proposal.prepared or {}).get(group['key'], 0)
            remaining = group['quantity'] - packed if proposal is active else 0
            for item in group['products']:
                key = (item['code'], item['description'])
                row = totals.setdefault(key, dict(code=item['code'],description=item['description'],total=Decimal(0),remaining=Decimal(0),packed=Decimal(0)))
                units = Decimal(item['units'])
                row['total'] += units*(packed+remaining); row['remaining'] += units*remaining; row['packed'] += units*packed
    return [dict(row, total=str(row['total']), remaining=str(row['remaining']), packed=str(row['packed']))
            for row in totals.values() if row['total'] > 0]
