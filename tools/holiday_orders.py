"""Proposal snapshots and quantities for holiday orders; no warehouse mutations."""
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation
from copy import deepcopy
from hashlib import sha256
import json
from models import HolidayOrderProposal, HolidayOrderProgress
from extensions import db


def prepared_count(card):
    return sum(sum((p.prepared or {}).values()) for p in card.proposals)


def active_proposal(card):
    return next((p for p in reversed(card.proposals) if p.status == 'approved'), None)


def proposal_data(p):
    return dict(id=p.id, kind=p.kind, status=p.status, quantity=p.quantity, budget=str(p.budget),
                note=p.note, prepared_base=p.prepared_base, compositions=[dict(g,type_key=composition_type(g,p.budget)) for g in p.compositions],
                prepared=p.prepared or {}, created_at=p.created_at.isoformat(),
                approved_at=p.approved_at.isoformat() if p.approved_at else None)


def composition_type(group,budget):
    products={}
    for product in group['products']:
        key=(product['code'],product['description'])
        products[key]=products.get(key,Decimal(0))+Decimal(product['units'])
    identity=[group['label'],str(Decimal(group.get('budget',budget)).quantize(Decimal('.01'))),
              [[code,name,str(units.normalize())] for (code,name),units in sorted(products.items())]]
    return sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()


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
        normalized_group=dict(key=str(index+1), label=short_text(group.get('label', ''), 100) or f'Composizione {index+1}', quantity=count, products=rows)
        if 'budget' in group: normalized_group['budget']=str(decimal_text(group['budget'],maximum='9999999999.99',places=2))
        normalized.append(normalized_group)
    if sum(group['quantity'] for group in normalized) != quantity - prepared:
        raise ValueError(f'Le composizioni devono coprire le {quantity-prepared} confezioni ancora da preparare.')
    row = HolidayOrderProposal(card_id=card.id, kind=kind, status='draft', quantity=quantity, budget=budget,
        note=short_text(payload.get('note', ''), 5000), prepared_base=prepared, compositions=normalized, prepared={})
    card.proposals.append(row)
    return row


def adjust_quantity(card,payload):
    """Version a single package type without rewriting already packed batches."""
    source_id=payload.get('proposal_id');key=payload.get('composition_key');direction=payload.get('direction')
    if type(source_id) is not int or not isinstance(key,str): raise ValueError('Seleziona un tipo di pacco valido.')
    if direction not in ('add','remove'): raise ValueError('Scegli se aggiungere o togliere pacchi.')
    amount=integer(payload.get('quantity'),1)
    source=next((p for p in card.proposals if p.id==source_id),None)
    group=next((g for g in source.compositions if g['key']==key),None) if source else None
    current=active_proposal(card) or (card.proposals[-1] if card.proposals else None)
    if group is None or current is None: raise ValueError('Tipo di pacco non appartenente a questo ordine.')
    if source is not current and not (source.prepared or {}).get(key,0):
        raise ValueError('La riga non è più attuale. Riapri la scheda aggiornata.')
    target=composition_type(group,source.budget);remaining=[];matching=[]
    for g in current.compositions:
        count=g['quantity']-(current.prepared or {}).get(g['key'],0)
        if count<=0: continue
        copy=deepcopy(g);copy['quantity']=count
        remaining.append(copy)
        if composition_type(g,current.budget)==target: matching.append(copy)
    removable=sum(g['quantity'] for g in matching)
    if direction=='remove' and amount>removable:
        raise ValueError(f'Puoi togliere al massimo {removable} pacchi di questo tipo, non ancora preparati.')
    new_total=current.quantity+(amount if direction=='add' else -amount)
    if new_total<1: raise ValueError('Mantieni almeno un pacco oppure sposta l’ordine in Annullati.')
    integer(new_total,max(1,prepared_count(card)))
    assigned=sum(row.quantity for row in card.deliveries)
    if assigned>new_total: raise ValueError(f'Consegne e ritiri prevedono {assigned} pacchi: riduci prima le destinazioni nella Modifica scheda.')
    if direction=='add':
        if matching: matching[0]['quantity']+=amount
        else:
            copy=deepcopy(group);copy['quantity']=amount
            if Decimal(copy.get('budget',source.budget))!=current.budget: copy['budget']=str(copy.get('budget',source.budget))
            remaining.append(copy)
    else:
        subtract=amount
        for g in matching:
            removed=min(subtract,g['quantity']);g['quantity']-=removed;subtract-=removed
    note=short_text(payload.get('note',''),1000)
    message=f"Quantità «{group['label']}»: {'+' if direction=='add' else '-'}{amount} pacchi. Totale ordine {current.quantity} → {new_total}."
    approved=active_proposal(card) is not None
    row=create_proposal(card,dict(kind='variation' if approved else current.kind,quantity=new_total,budget=str(current.budget),
        compositions=[g for g in remaining if g['quantity']>0],note=message+(' '+note if note else '')))
    db.session.flush()
    if approved: approve_proposal(card,row.id)
    else: current.status='superseded'
    return row


def add_package(card,payload):
    """Append one edited package while preserving all existing ordered packages."""
    mode=payload.get('mode');package=payload.get('package')
    if mode not in ('scratch','copy') or not isinstance(package,dict): raise ValueError('Scegli come creare il nuovo pacco.')
    source=None
    if mode=='copy':
        from tools.holiday_order_sources import get_source
        source=get_source(payload.get('source_proposal_id'),payload.get('source_composition_key'))
        if source is None: raise ValueError('Seleziona un prototipo o una proposta di partenza validi.')
    quantity=integer(package.get('quantity'),1)
    label=short_text(package.get('label'),100,True)
    budget=decimal_text(package.get('budget'),maximum='9999999999.99',places=2)
    products=package.get('products')
    if not isinstance(products,list) or not products: raise ValueError('Aggiungi almeno un articolo al nuovo pacco.')
    note=short_text(payload.get('note',''),1000)
    current=active_proposal(card) or (card.proposals[-1] if card.proposals else None)
    approved=active_proposal(card) is not None
    remaining=[]
    if current:
        for group in current.compositions:
            count=group['quantity']-(current.prepared or {}).get(group['key'],0)
            if count>0:
                copy=deepcopy(group);copy['quantity']=count;remaining.append(copy)
    remaining.append(dict(label=label,quantity=quantity,budget=str(budget),products=products))
    total=(current.quantity if current else 0)+quantity
    integer(total,1)
    origin=f" Da {source['kind']} #{source['proposal_id']}, composizione {source['composition_key']}." if source else ' Creato da zero.'
    message=f'Aggiunta ordine «{label}»: {quantity} pacchi.'+origin+(' '+note if note else '')
    row=create_proposal(card,dict(kind='variation' if approved else current.kind if current and current.kind=='prototype' else 'proposal',
        quantity=total,budget=str(current.budget if current else budget),compositions=remaining,note=message))
    db.session.flush()
    if approved: approve_proposal(card,row.id)
    elif current: current.status='superseded'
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
    typed={}
    for delivery in card.deliveries:
        if delivery.package_type_key:
            typed[delivery.package_type_key]=typed.get(delivery.package_type_key,0)+delivery.quantity
    if typed:
        capacities={}
        for version in card.proposals:
            for group in version.compositions:
                key=composition_type(group,version.budget)
                count=group['quantity'] if version.id==proposal.id else (version.prepared or {}).get(group['key'],0)
                capacities[key]=capacities.get(key,0)+count
        if any(key not in capacities or count>capacities[key] for key,count in typed.items()):
            raise ValueError('Le destinazioni superano la quantitÃ  approvata per un tipo di pacco: aggiorna prima consegne e ritiri.')
    for row in card.proposals:
        if row.id != proposal.id and row.status in ('approved', 'draft'): row.status = 'superseded'
    proposal.status = 'approved'; proposal.approved_at = datetime.utcnow()
    if card.delivered_count >= proposal.quantity:
        card.completed_on = card.completed_on or datetime.now(ZoneInfo('Europe/Rome')).date()
    else:
        card.completed_on = None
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
        if card.delivered_count >= active.quantity:
            card.completed_on = datetime.now(ZoneInfo('Europe/Rome')).date()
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
