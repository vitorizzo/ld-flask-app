"""Capture ORM customer-order changes across Kiosk, Plancia, PWA and Slack."""
from sqlalchemy import event, select
from collections.abc import Mapping
from models import SlackOrder, SlackOrderEvent, BoardCardEvent, DeliveryRoute, OrderStatus
from tools.board_card_history import event_values, logger

FIELDS={'customer_display':'Cliente','customer_key':'Collegamento cliente','route_id':'Giro',
        'planned_delivery_at':'Consegna prevista','status':'Stato','raw_text':'Testo ordine',
        'has_issues':'Anomalie','closed_at':'Chiusura','document_issued':'Documento emesso',
        'evaded_at':'Evasione','order_date':'Data ordine'}


def values(row, connection):
    result={}
    for key,label in FIELDS.items():
        value=row[key] if isinstance(row,Mapping) else getattr(row,key)
        if key=='route_id' and value is not None:
            value=dict(id=value,nome=connection.execute(select(DeliveryRoute.name).where(DeliveryRoute.id==value)).scalar() or str(value))
        if key=='status' and value:
            value=dict(codice=value,nome=connection.execute(select(OrderStatus.label).where(OrderStatus.code==value)).scalar() or value)
        result[label]=value.isoformat() if hasattr(value,'isoformat') else value
    return result


def write(connection, order, action, before, after):
    changes={k:dict(prima=before.get(k),dopo=after.get(k)) for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}
    if not changes:return
    connection.execute(BoardCardEvent.__table__.insert().values(**event_values(
        'customer',order.id,order.customer_display,action,changes)))
    logger.info('Evento ordine registrato in transazione card_id=%s action=%s',order.id,action)


@event.listens_for(SlackOrder,'after_insert')
def created(mapper, connection, order):
    write(connection,order,'Ordine creato',{},values(order,connection))


@event.listens_for(SlackOrder,'before_update')
def updated(mapper, connection, order):
    old=connection.execute(select(SlackOrder.__table__).where(SlackOrder.id==order.id)).first()
    if old:write(connection,order,'Ordine modificato',values(old._mapping,connection),values(order,connection))


@event.listens_for(SlackOrder,'before_delete')
def deleted(mapper, connection, order):
    write(connection,order,'Ordine eliminato',values(order,connection),{})


@event.listens_for(SlackOrderEvent,'after_insert')
def material(mapper, connection, item):
    # Field changes above already cover these events; keep material/note additions separately.
    if item.type in {'status_change','message_changed','customer_link','delivery_manual','document_flag'}:return
    order=connection.execute(select(SlackOrder.__table__).where(SlackOrder.id==item.order_id)).first()
    if order is None:return
    payload=item.payload or {}
    details={k:payload[k] for k in ('text','note','reaction','reason') if payload.get(k) is not None}
    if item.type=='created':details={}
    attachments=payload.get('attachments') or payload.get('files')
    if isinstance(attachments,list):
        details['Allegati']=[{k:a[k] for k in ('title','name','filename','mimetype','size') if k in a} for a in attachments if isinstance(a,dict)]
    if not details:return
    labels={'created':'Allegati ordine iniziale','append_text':'Aggiunta al testo ordine','note':'Nota aggiunta','reaction':'Reaction Slack',
            'attachments':'Allegati aggiunti','attachment':'Allegato aggiunto'}
    connection.execute(BoardCardEvent.__table__.insert().values(**event_values('customer',item.order_id,
        order.customer_display,labels.get(item.type,'Aggiornamento ordine · '+item.type),
        {k:dict(prima=None,dopo=v) for k,v in details.items()})))
    logger.info('Evento materiale ordine card_id=%s type=%s',item.order_id,item.type)
