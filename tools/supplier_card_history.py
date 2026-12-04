"""Transactional supplier card history, independent of application log retention."""
from flask import has_request_context
from extensions import db
from models import SupplierCardEvent, SupplierBoardColumn, BusinessRegistry
from tools.log_utils import get_logger

logger = get_logger('supplier_orders')
FIELDS = {'title':'Titolo', 'notes':'Note', 'reference':'Riferimento',
          'expected_date':'Arrivo previsto', 'order_text':'Ordine',
          'transmission_notes':'Note da trasmettere', 'cash_on_delivery':'Contrassegno',
          'payment_terms':'Termini pagamento', 'payment_terms_other':'Altri termini',
          'payment_date':'Data pagamento', 'is_archived':'Archiviata', 'is_draft':'Bozza',
          'order_pdf_filename':'PDF ordine'}


def snapshot(card):
    if card is None: return {}
    result = {}
    for key, label in FIELDS.items():
        value = getattr(card, key)
        result[label] = value.isoformat() if hasattr(value, 'isoformat') else value
    column = db.session.get(SupplierBoardColumn, card.column_id) if card.column_id else None
    supplier = db.session.query(BusinessRegistry.display_name).filter_by(id=card.supplier_id).first() if card.supplier_id else None
    result['Colonna'] = column.name if column else None
    result['Fornitore'] = {'id':card.supplier_id, 'nome':supplier[0]} if supplier else None
    result['Allegati'] = [dict(id=a.id, nome=a.filename, dimensione=a.size) for a in card.attachments]
    from tools.supplier_board_sections import rich_text
    result['Sezioni'] = {s.section.name if s.section else str(s.section_id):rich_text(s.content_html)[1] for s in card.sections}
    result['Prodotti'] = [dict(codice=l.matrix_code, descrizione=l.description, quantita=l.quantity,
                            codice_fornitore=l.supplier_code, descrizione_ordine=l.order_description) for l in card.order_lines]
    return result


def record(card, action, before=None, after=None, user=None):
    after = snapshot(card) if after is None else after
    before = before or {}
    changes = {key:dict(prima=before.get(key), dopo=after.get(key))
               for key in before.keys() | after.keys() if before.get(key) != after.get(key)}
    if not changes and action == 'Scheda modificata': return
    if user is None and has_request_context():
        from tools.role_required import get_current_user
        user = get_current_user()
    actor_id = getattr(user, 'id', None)
    name = ' '.join(filter(None, [getattr(user, 'name', None), getattr(user, 'surname', None)]))
    name = name or getattr(user, 'username', None) or ('Utente '+str(actor_id) if actor_id is not None else 'Sistema')
    db.session.add(SupplierCardEvent(card_id=card.id, card_title=card.title,
        actor_id=actor_id, actor_name=name[:255], action=action, changes=changes))
    logger.info('Cronologia scheda accodata card_id=%s actor_id=%s action=%s', card.id, actor_id, action)
