"""Canonical grouping, instructions and audit for article import conflicts."""
import hashlib
import json
from datetime import datetime
from sqlalchemy import delete
from extensions import db
from models import Articoli, ImportConflict, ImportConflictAction, ImportConflictResolution
from tools.article_conflicts import normalize_article_conflict, merge_articles

DESCRIPTION_TYPE='CODICE_RIASSEGNATO_O_DESC_DISCORDANTE'
DESCRIPTION_TYPES={DESCRIPTION_TYPE,'DESCRIZIONE_DIVERGENTE'}
ARTICLE_TYPES=DESCRIPTION_TYPES|{'RICODIFICA_ARTICOLO'}
FIELDS=('descrizione','descrizione_aggiuntiva')


def description_key(description, additional):
    return (str(description or '').strip(),str(additional or '').strip())


def text_hash(value):
    value=str(value or '').strip()
    return hashlib.sha256(value.encode('utf8')).hexdigest() if value else None


def conflict_fingerprint(kind, raw):
    if kind not in ARTICLE_TYPES:
        value=[kind,raw]
    else:
        p=normalize_article_conflict(raw)
        old,new=p.get('old_code'),p.get('cod_art') or p.get('entity_key')
        if not new:
            value=[kind,raw]
        else:
            recoding=bool(old and old!=new)
            csv=p.get('csv') or {};before=p.get('db') or {}
            keys=[field for field in FIELDS if field in csv or field in before]
            # Prices and capture/run metadata do not affect descriptive decisions.
            value=['recoding' if recoding else DESCRIPTION_TYPE,old if recoding else None,new,
                   {k:str(csv.get(k) or '').strip() for k in keys},
                   {k:str(before.get(k) or '').strip() for k in keys}]
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,default=str).encode('utf8')).hexdigest()


def pending_groups(kind=None,lock=False):
    query=ImportConflict.query.filter_by(status='pending')
    if kind:query=query.filter_by(type=kind)
    if lock:query=query.with_for_update()
    rows=query.order_by(ImportConflict.created_at,ImportConflict.id).all()
    groups={}
    for row in rows:groups.setdefault(conflict_fingerprint(row.type,row.payload),[]).append(row)
    return list(groups.values())


class ConflictContext:
    """One read of rules/pending per snapshot instead of queries for every article."""
    def __init__(self):
        self.pending_by_key={}
        for row in ImportConflict.query.filter(ImportConflict.status=='pending',ImportConflict.type.in_(ARTICLE_TYPES)).all():
            self.remember(row)
        self.rules={}
        for row in ImportConflictResolution.query.order_by(ImportConflictResolution.created_at.desc(),ImportConflictResolution.id.desc()).all():
            kind=DESCRIPTION_TYPE if row.type in DESCRIPTION_TYPES else row.type
            key=(kind,row.entity_key,row.field,row.mode,row.csv_value_hash if row.mode!='ALWAYS' else None,row.db_value_hash if row.mode!='ALWAYS' else None)
            self.rules.setdefault(key,row)
    def remember(self,row):
        self.pending_by_key.setdefault(conflict_fingerprint(row.type,row.payload),row)
    def pending(self,kind,payload):
        return self.pending_by_key.get(conflict_fingerprint(kind,payload))
    def rule(self,kind,code,field,csv,before):
        kind=DESCRIPTION_TYPE if kind in DESCRIPTION_TYPES else kind
        candidates=[self.rules.get((kind,str(code),field,'ALWAYS',None,None)),self.rules.get((kind,str(code),field,'CONDITIONAL',text_hash(csv),text_hash(before)))]
        return max((r for r in candidates if r),key=lambda r:(r.created_at,r.id)) if any(candidates) else None


def article_snapshot(code):
    article=db.session.get(Articoli,code) if code else None
    return None if article is None else dict(cod_art=article.cod_art,id_art=article.id_art,
        descrizione=article.descrizione,descrizione_aggiuntiva=article.descrizione_aggiuntiva,ppc=article.ppc,cpp=article.cpp)


def conflict_view(row):
    p=normalize_article_conflict(row.payload)
    new=p.get('cod_art') or p.get('entity_key');old=p.get('old_code')
    live=article_snapshot(new);old_live=article_snapshot(old) if old and old!=new else None
    recoding=bool(old and old!=new)
    historical=p.get('db') or {}
    if live and not recoding:
        p['db']={field:live.get(field) for field in FIELDS if field in (p.get('csv') or {})}
    revision=hashlib.sha256(json.dumps([row.id,row.status,row.type,row.payload,live,old_live],sort_keys=True,default=str).encode()).hexdigest()
    return dict(id=row.id,type=row.type,payload=p,current_article=live,old_article=old_live,
                historical_db=historical,revision=revision,created_at=row.created_at.isoformat() if row.created_at else None)


def upsert_rule(kind,code,field,csv,before,action,mode):
    # One instruction per field/decision, never one per physical duplicate.
    # Keep decision chronology so a new conditional choice can supersede an old ALWAYS.
    db.session.add(ImportConflictResolution(type=kind,entity_key=code,field=field,action=action,mode=mode,
        csv_value=csv,db_value=before,csv_value_hash=text_hash(csv),db_value_hash=text_hash(before)))
    return 1


def resolve_instruction(data,user_id):
    if not isinstance(data,dict) or not isinstance(data.get('id'),int) or isinstance(data.get('id'),bool):
        raise ValueError('Richiesta non valida.')
    groups=pending_groups(lock=True)
    row=next((c for g in groups for c in g if c.id==data['id']),None)
    if row is None:raise ConflictChanged('Conflitto già gestito o non trovato. Ricarica la coda.')
    p0=normalize_article_conflict(row.payload)
    codes=[v for v in [p0.get('cod_art') or p0.get('entity_key'),p0.get('old_code')] if v]
    Articoli.query.filter(Articoli.cod_art.in_(codes)).order_by(Articoli.cod_art).populate_existing().with_for_update().all()
    view=conflict_view(row)
    if data.get('revision')!=view['revision']:raise ConflictChanged('Dati cambiati o pagina non aggiornata. Ricarica il conflitto prima di decidere.')
    members=next(g for g in groups if row.id in {c.id for c in g})
    p=view['payload'];new=p.get('cod_art') or p.get('entity_key');old=p.get('old_code')
    action=data.get('action');mode=data.get('mode','CONDITIONAL')
    if mode not in {'CONDITIONAL','ALWAYS'}:raise ValueError('Modalità della regola non valida.')
    audit_before=dict(source_payload=row.payload,current_article=view['current_article'],old_article=view['old_article'])
    created=0;moved=None
    if action=='MERGE':
        if not old or old==new:raise ValueError('Questa segnalazione non identifica due codici.')
        moved=merge_articles(old,new)
        members=[c for g in groups for c in g if (normalize_article_conflict(c.payload).get('old_code'),normalize_article_conflict(c.payload).get('cod_art'))==(old,new)]
    elif action=='KEEP_SEPARATE' or (old and old!=new and action=='KEEP_DB'):
        if not old or old==new:raise ValueError('Questa segnalazione non confronta due articoli.')
        action='KEEP_SEPARATE'
        created=upsert_rule('RICODIFICA_ARTICOLO',new,'old_code',old,old,'KEEP_DB','CONDITIONAL')
    elif action=='SKIP':pass
    else:
        if old and old!=new:raise ValueError('Per codici diversi scegli Mantieni distinti oppure Fusione esplicita.')
        if row.type not in DESCRIPTION_TYPES:raise ValueError('Tipo di conflitto non risolvibile con queste istruzioni.')
        article=Articoli.query.filter_by(cod_art=new).with_for_update().first()
        if article is None:raise ValueError('Articolo non più presente.')
        csv={k:v for k,v in (p.get('csv') or {}).items() if k in FIELDS}
        choices=data.get('fields') if action=='FIELDS' else {k:action for k in csv}
        if not csv or not isinstance(choices,dict) or set(choices)!=set(csv) or any(v not in {'KEEP_CSV','KEEP_DB'} for v in choices.values()):
            raise ValueError('Scegli Importazione o DB per ogni campo descrittivo.')
        for field in csv:
            before=getattr(article,field);incoming=csv[field]
            incoming='' if incoming is None else str(incoming).strip()
            if field=='descrizione' and not incoming:raise ValueError('La descrizione non può essere vuota.')
            created+=upsert_rule(DESCRIPTION_TYPE,new,field,incoming,before,choices[field],mode)
            if choices[field]=='KEEP_CSV':setattr(article,field,incoming)
    now=datetime.utcnow()
    for c in members:
        c.status='skipped' if action=='SKIP' else 'resolved';c.resolved_at=now;c.resolved_by=user_id
        if moved is not None:c.payload={**(c.payload or {}),'merge_result':dict(old_code=old,new_code=new,references=moved)}
    after=dict(current_article=article_snapshot(new),instructions=data.get('fields'),mode=mode,references=moved)
    db.session.add(ImportConflictAction(conflict_id=row.id,type=row.type,key=str(new or '')[:255],action=action,
        before=audit_before,after=after,applied=action!='SKIP',applied_by=user_id))
    db.session.commit()
    return dict(ok=True,resolved=True,merged=action=='MERGE',duplicates_resolved=len(members),rules_created=created,action=action)


class ConflictChanged(ValueError):
    pass


def deduplicate_pending(user_id=None):
    removed=0;groups=pending_groups(lock=True)
    for members in groups:
        if len(members)<2:continue
        keeper=members[0];ids=[c.id for c in members[1:]]
        before=[dict(id=c.id,run_id=c.run_id,type=c.type,payload=c.payload,status=c.status,
                     created_at=c.created_at.isoformat(),resolved_at=c.resolved_at.isoformat() if c.resolved_at else None,
                     resolved_by=c.resolved_by) for c in members]
        ImportConflictAction.query.filter(ImportConflictAction.conflict_id.in_(ids)).update({'conflict_id':keeper.id},synchronize_session=False)
        db.session.add(ImportConflictAction(conflict_id=keeper.id,type=keeper.type,key=str(normalize_article_conflict(keeper.payload).get('cod_art') or '')[:255],
            action='DEDUPLICATE',before={'rows':before},after={'kept_id':keeper.id,'removed_ids':ids},applied=True,applied_by=user_id))
        db.session.execute(delete(ImportConflict.__table__).where(ImportConflict.id.in_(ids)))
        removed+=len(ids)
    db.session.flush()
    return dict(removed=removed,remaining=len(groups))
