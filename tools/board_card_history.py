"""Shared transactional history for customer orders and corporate packages."""
from datetime import datetime, timezone
from contextvars import ContextVar
from flask import has_request_context, jsonify, request
from flask_login import current_user
from extensions import db
from models import BoardCardEvent
from tools.log_utils import get_logger

logger = get_logger('board_card_history')
integration_actor = ContextVar('board_history_integration_actor', default=None)


def actor():
    external = integration_actor.get()
    if external: return dict(actor_id=None, actor_name=external[:255])
    if has_request_context():
        try:
            user = current_user
            if user.is_authenticated:
                name = ' '.join(filter(None, [user.name, user.surname])) or f'Utente {user.id}'
                return dict(actor_id=user.id, actor_name=name[:255])
        except AttributeError:
            pass
        # Also supports the central authorization resolver used by isolated tests.
        try:
            from tools.role_required import get_current_user
            user = get_current_user()
            name = ' '.join(filter(None, [getattr(user,'name',None),getattr(user,'surname',None)]))
            if getattr(user,'id',None) is not None:
                return dict(actor_id=user.id, actor_name=(name or f'Utente {user.id}')[:255])
        except Exception:
            pass
        return dict(actor_id=None, actor_name='Utente non autenticato')
    return dict(actor_id=None, actor_name='Sistema')


def event_values(board, card_id, title, action, changes):
    return dict(board=board, card_id=card_id, card_title=(title or 'Ordine')[:255],
                action=action[:300], changes=changes, created_at=datetime.utcnow(), **actor())


def record(board, card, action, before, after):
    changes = {key:dict(prima=before.get(key),dopo=after.get(key))
               for key in before.keys() | after.keys() if before.get(key)!=after.get(key)}
    if not changes: return
    db.session.add(BoardCardEvent(**event_values(board,card.id,card.title,action,changes)))
    logger.info('Evento accodato board=%s card_id=%s action=%s',board,card.id,action)


def history_response(board, ids):
    page=max(1,request.args.get('page',1,type=int))
    rows=BoardCardEvent.query.filter(BoardCardEvent.board==board,BoardCardEvent.card_id.in_(ids)).order_by(
        BoardCardEvent.created_at.desc(),BoardCardEvent.id.desc()).offset((page-1)*50).limit(51).all()
    response=jsonify(ok=True,page=page,has_more=len(rows)>50,events=[dict(id=row.id,card_id=row.card_id,
        action=row.action,actor=row.actor_name,actor_id=row.actor_id,
        at=row.created_at.replace(tzinfo=timezone.utc).isoformat(),changes=row.changes) for row in rows[:50]])
    response.headers['Cache-Control']='private, no-store'
    return response
