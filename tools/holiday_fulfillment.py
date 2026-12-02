"""Split destinations and conserved product quantities for holiday packaging."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from models import HolidayOrderDelivery, HolidayOrderSupply, HolidayOrderSupplyEvent
from tools.holiday_orders import integer, short_text, decimal_text, active_proposal, requirements, composition_type

STATES = {'available':'Disponibili', 'to_order':'Da ordinare', 'incoming':'In arrivo',
          'arrived':'Arrivati', 'to_replace':'Da sostituire'}
READY = {'available', 'arrived', 'replaced'}


def product_key(code, description):
    return sha256(json.dumps([code,description],ensure_ascii=False).encode()).hexdigest()


def order_quantity(card):
    proposal=active_proposal(card) or (card.proposals[-1] if card.proposals else None)
    return proposal.quantity if proposal else 0


def package_types(card):
    """Current package type capacities, including previously prepared batches."""
    active=active_proposal(card) or (card.proposals[-1] if card.proposals else None)
    if not active: return []
    rows={}
    for proposal in card.proposals:
        for group in proposal.compositions:
            key=composition_type(group,proposal.budget)
            prepared=(proposal.prepared or {}).get(group['key'],0)
            current=proposal.id==active.id
            quantity=group['quantity'] if current else prepared
            if quantity<=0: continue
            row=rows.setdefault(key,dict(key=key,label=group['label'],quantity=0))
            row['quantity']+=quantity
            if current: row['label']=group['label']
    return list(rows.values())


def delivery_data(row):
    return dict(id=row.id,quantity=row.quantity,requested_date=row.requested_date.isoformat() if row.requested_date else '',
                place=row.place,method=row.method,delivered_count=row.delivered_count,
                package_type_key=row.package_type_key,route_board_entry_id=row.route_board_entry_id,
                route_id=row.route_board_entry.route_id if row.route_board_entry else None,
                route_board_entry_sent=bool(row.route_board_entry and row.route_board_entry.sent_at and row.route_board_entry.slack_message_ts))


def save_deliveries(card, payload):
    if 'deliveries' not in payload: return
    rows=payload['deliveries']
    if not isinstance(rows,list) or len(rows)>100: raise ValueError('Destinazioni non valide (massimo 100).')
    had_plans=bool(card.deliveries)
    existing={row.id:row for row in card.deliveries};seen=set();normalized=[]
    for raw in rows:
        if not isinstance(raw,dict): raise ValueError('Destinazione non valida.')
        row_id=raw.get('id')
        if row_id is not None:
            if type(row_id) is not int or row_id not in existing or row_id in seen: raise ValueError('Destinazione non appartenente alla scheda o duplicata.')
            seen.add(row_id)
        row=existing.get(row_id)
        quantity=integer(raw.get('quantity'),1)
        place=short_text(raw.get('place'),300,True);method=raw.get('method')
        if method not in ('delivery','pickup'): raise ValueError('Scegli Consegna o Ritiro.')
        requested=raw.get('requested_date','')
        if not isinstance(requested,str): raise ValueError('Data consegna richiesta non valida.')
        try: requested=date.fromisoformat(requested) if requested else None
        except ValueError: raise ValueError('Data consegna richiesta non valida.')
        if row and row.delivered_count:
            if quantity<row.delivered_count: raise ValueError('La destinazione contiene già più confezioni consegnate.')
            if (place,method,requested)!=(row.place,row.method,row.requested_date) and row.place!='Da definire (consegne pregresse)':
                raise ValueError('Una destinazione con consegne registrate conserva luogo, modalità e data. Aggiungi una nuova destinazione per il residuo.')
        type_key=raw.get('package_type_key') or None
        if type_key is not None and (not isinstance(type_key,str) or len(type_key)!=64):
            raise ValueError('Tipo di pacco non valido.')
        if row and row.delivered_count and row.package_type_key and type_key!=row.package_type_key:
            raise ValueError('Una destinazione con consegne registrate conserva il tipo di pacco.')
        normalized.append((row,quantity,place,method,requested,type_key))
    if any(row.delivered_count and row.id not in seen for row in card.deliveries):
        raise ValueError('Non puoi rimuovere destinazioni con confezioni già consegnate.')
    total=sum(row[1] for row in normalized);quantity=order_quantity(card)
    if total>1000000 or (quantity and total>quantity): raise ValueError('Le destinazioni superano il numero di confezioni ordinate.')
    capacities={item['key']:item['quantity'] for item in package_types(card)}
    assigned={}
    for row,count,_,_,_,type_key in normalized:
        if row is None and capacities and not type_key:
            raise ValueError('Seleziona il tipo di pacco per questa nuova destinazione.')
        if type_key:
            if type_key not in capacities: raise ValueError('Il tipo di pacco selezionato non appartiene alla proposta approvata.')
            assigned[type_key]=assigned.get(type_key,0)+count
    if any(count>capacities[key] for key,count in assigned.items()):
        raise ValueError('Le destinazioni superano la quantitÃ  ordinata per uno dei tipi di pacco.')
    card.deliveries=[row for row in card.deliveries if row.id in seen]
    for row,count,place,method,requested,type_key in normalized:
        if row is None:
            row=HolidayOrderDelivery(delivered_count=0);card.deliveries.append(row)
        row.quantity=count;row.place=place;row.method=method;row.requested_date=requested
        if not row.delivered_count or not row.package_type_key: row.package_type_key=type_key
    dates=[row.requested_date for row in card.deliveries if row.requested_date]
    card.expected_date=min(dates) if dates else None if rows or had_plans else card.expected_date


def bucket_total(buckets, ready_only=False):
    return sum((Decimal(b['quantity']) for b in buckets if not ready_only or b['status'] in READY),Decimal(0))


def normalized_buckets(buckets):
    return [dict(b,quantity=str(Decimal(b['quantity']))) for b in buckets if Decimal(b['quantity'])>0]


def supply_record(card,key):
    row=next((row for row in card.supplies if row.product_key==key),None)
    if row is None:
        row=HolidayOrderSupply(product_key=key,buckets=[]);card.supplies.append(row)
    return row


def log_supply(card,key,action,message,before,after):
    card.supply_events.append(HolidayOrderSupplyEvent(product_key=key,action=action,message=message,
                                                     before=deepcopy(before),after=deepcopy(after)))


def reconcile_supplies(card):
    needed={product_key(r['code'],r['description']):Decimal(r['remaining']) for r in requirements(card)}
    names={product_key(p['code'],p['description']):p['description'] for proposal in card.proposals for group in proposal.compositions for p in group['products']}
    for row in card.supplies:
        before=deepcopy(row.buckets);after=deepcopy(before)
        excess=bucket_total(after)-needed.get(row.product_key,Decimal(0))
        # Release pending needs first, then unused ready products. Keep history.
        for bucket in sorted(after,key=lambda b:b['status'] in READY):
            if excess<=0: break
            removed=min(excess,Decimal(bucket['quantity']));bucket['quantity']=str(Decimal(bucket['quantity'])-removed);excess-=removed
        after=normalized_buckets(after)
        if after!=before:
            row.buckets=after;log_supply(card,row.product_key,'rebase',names.get(row.product_key,'Prodotto')+': quantità residue riallineate alla nuova proposta approvata.',before,after)


def supply_data(card):
    records={row.product_key:row for row in card.supplies};result=[]
    used={}
    for event in card.supply_events:
        if event.action!='packed': continue
        after={b['key']:Decimal(b['quantity']) for b in event.after}
        for bucket in event.before:
            if bucket['status']!='replaced': continue
            quantity=Decimal(bucket['quantity'])-after.get(bucket['key'],Decimal(0))
            if quantity>0:
                item=used.setdefault(event.product_key,{}).setdefault(bucket['key'],dict(code=bucket['code'],description=bucket['description'],quantity=Decimal(0)))
                item['quantity']+=quantity
    for requirement in requirements(card):
        key=product_key(requirement['code'],requirement['description']);row=records.get(key)
        buckets=deepcopy(row.buckets if row else [])
        remaining=Decimal(requirement['remaining']);unknown=max(Decimal(0),remaining-bucket_total(buckets))
        ready=bucket_total(buckets,True);missing=max(Decimal(0),remaining-ready)
        result.append(dict(requirement,key=key,buckets=buckets,unverified=str(unknown),ready=str(ready),missing=str(missing),
            used_replacements=[dict(b,quantity=str(b['quantity'])) for b in used.get(key,{}).values()]))
    return result


def move_supply(card,payload):
    if not active_proposal(card): raise ValueError('Approva prima una proposta cliente.')
    key=payload.get('product_key');data=next((r for r in supply_data(card) if r['key']==key),None)
    if data is None: raise ValueError('Prodotto non appartenente al fabbisogno di questo ordine.')
    quantity=decimal_text(payload.get('quantity'),maximum='1000000000000')
    if quantity<=0: raise ValueError('Indica una quantità positiva.')
    row=supply_record(card,key);before=deepcopy(row.buckets);after=deepcopy(before)
    source=payload.get('from');target=payload.get('to')
    source_bucket=next((b for b in after if b['key']==source),None)
    source_quantity=Decimal(data['unverified']) if source=='unverified' else Decimal(source_bucket['quantity']) if source_bucket else Decimal(0)
    if quantity>source_quantity: raise ValueError('La quantità supera i pezzi presenti nello stato di partenza.')
    if target=='replaced':
        code=short_text(payload.get('replacement_code',''),80)
        description=short_text(payload.get('replacement_description'),300,True)
        if (code,description)==(data['code'],data['description']): raise ValueError('Indica un prodotto sostitutivo diverso dall’originale.')
        target_key='replacement_'+product_key(code,description)
        target_bucket=dict(key=target_key,status='replaced',code=code,description=description,quantity='0')
        target_label='Sostituito con '+description
    elif isinstance(target,str) and target in STATES:
        target_key=target;target_bucket=dict(key=target,status=target,quantity='0');target_label=STATES[target]
    elif target=='unverified': target_key=target;target_bucket=None;target_label='Da verificare'
    else: raise ValueError('Stato di destinazione non valido.')
    if source==target_key: raise ValueError('Scegli uno stato di destinazione diverso.')
    if source_bucket: source_bucket['quantity']=str(Decimal(source_bucket['quantity'])-quantity)
    if target_bucket:
        bucket=next((b for b in after if b['key']==target_key),None)
        if bucket is None: bucket=target_bucket;after.append(bucket)
        bucket['quantity']=str(Decimal(bucket['quantity'])+quantity)
    row.buckets=normalized_buckets(after)
    source_label='Da verificare' if source=='unverified' else ('Sostituito con '+source_bucket['description'] if source_bucket and source_bucket['status']=='replaced' else STATES.get(source,'Stato precedente'))
    log_supply(card,key,'move',f"{data['description']}: {quantity} pezzi da «{source_label}» a «{target_label}».",before,row.buckets)


def confirm_all_supplies(card):
    if not active_proposal(card): raise ValueError('Approva prima una proposta cliente.')
    for data in supply_data(card):
        if Decimal(data['missing'])<=0: continue
        row=supply_record(card,data['key']);before=deepcopy(row.buckets)
        after=[deepcopy(b) for b in before if b['status'] in READY]
        available=next((b for b in after if b['key']=='available'),None)
        if available is None: available=dict(key='available',status='available',quantity='0');after.append(available)
        available['quantity']=str(Decimal(available['quantity'])+Decimal(data['missing']))
        row.buckets=normalized_buckets(after)
        log_supply(card,data['key'],'confirm_all',f"{data['description']}: confermata la presenza di tutti i {data['remaining']} pezzi residui, comprese le sostituzioni già presenti.",before,row.buckets)


def consume_supplies(card,group,count):
    demands={}
    for item in group['products']:
        key=product_key(item['code'],item['description'])
        demands[key]=demands.get(key,Decimal(0))+Decimal(item['units'])*count
    data={r['key']:r for r in supply_data(card)}
    if any(Decimal(data[key]['ready'])<quantity for key,quantity in demands.items()):
        raise ValueError('Prodotti insufficienti per queste confezioni: conferma disponibilità, arrivi o sostituzioni prima di prepararle.')
    for key,quantity in demands.items():
        row=supply_record(card,key);before=deepcopy(row.buckets);after=deepcopy(before);remaining=quantity
        for bucket in after:
            if bucket['status'] not in READY: continue
            used=min(remaining,Decimal(bucket['quantity']));bucket['quantity']=str(Decimal(bucket['quantity'])-used);remaining-=used
            if remaining==0: break
        row.buckets=normalized_buckets(after)
        log_supply(card,key,'packed',f"{data[key]['description']}: impiegati {quantity} pezzi in {count} confezioni «{group['label']}».",before,row.buckets)
