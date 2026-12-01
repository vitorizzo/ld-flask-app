"""Read reusable package compositions without loading whole customer cards."""
from copy import deepcopy
import json
from sqlalchemy import or_, cast, Text
from extensions import db
from models import HolidayOrderCard, HolidayOrderProposal

KINDS=('prototype','proposal','variation')


def source_query():
    return db.session.query(HolidayOrderProposal.id.label('proposal_id'),HolidayOrderProposal.kind,
        HolidayOrderProposal.status,HolidayOrderProposal.budget,HolidayOrderProposal.compositions,
        HolidayOrderCard.id.label('card_id'),HolidayOrderCard.title,HolidayOrderCard.customer,
        HolidayOrderCard.is_archived).join(HolidayOrderCard,HolidayOrderProposal.card_id==HolidayOrderCard.id).filter(HolidayOrderProposal.kind.in_(KINDS))


def source_data(row,group,details=False):
    result=dict(proposal_id=row.proposal_id,composition_key=group['key'],kind=row.kind,status=row.status,
        card_id=row.card_id,card_title=row.title,customer=row.customer,is_archived=row.is_archived,
        label=group['label'],quantity=group['quantity'],budget=str(group.get('budget',row.budget)))
    if details: result['products']=deepcopy(group['products'])
    return result


def find_sources(search='',kind=''):
    if not isinstance(search,str) or len(search)>200 or kind not in ('','prototype','proposal'):
        raise ValueError('Ricerca prototipi/proposte non valida.')
    search=search.strip();query=source_query()
    if kind: query=query.filter(HolidayOrderProposal.kind.in_(('prototype',) if kind=='prototype' else ('proposal','variation')))
    if search:
        def like(value): return '%'+value.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
        query=query.filter(or_(HolidayOrderCard.title.ilike(like(search),escape='!'),HolidayOrderCard.customer.ilike(like(search),escape='!'),
            cast(HolidayOrderProposal.compositions,Text).ilike(like(search),escape='!'),
            cast(HolidayOrderProposal.compositions,Text).ilike(like(json.dumps(search,ensure_ascii=True)[1:-1]),escape='!')))
    result=[]
    for row in query.order_by(HolidayOrderProposal.id.desc()).limit(60):
        for group in row.compositions:
            text=' '.join([row.title,row.customer,group['label']]+[p['code']+' '+p['description'] for p in group['products']]).casefold()
            if search and search.casefold() not in text: continue
            result.append(source_data(row,group))
            if len(result)==100:return result
    return result


def get_source(proposal_id,composition_key):
    if type(proposal_id) is not int or not isinstance(composition_key,str): return None
    row=source_query().filter(HolidayOrderProposal.id==proposal_id).first()
    group=next((g for g in row.compositions if g['key']==composition_key),None) if row else None
    return source_data(row,group,True) if group else None
