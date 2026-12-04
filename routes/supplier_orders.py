from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, request, url_for, send_file, current_app
from io import BytesIO
from datetime import date
from flask_login import current_user
from sqlalchemy import func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Articoli, Giacenza, SupplierOrderGroup, SupplierOrderGroupItem, SupplierOrderMatrixName
from tools.role_required import role_required
from models import SupplierBoardColumn, SupplierBoardCard, SupplierArrival, OperationalActivity, BusinessRegistry
from models import SupplierOrderSubgroup, SupplierOrderSubgroupMatrix
from models import SupplierOrderProductSettings
from tools.log_utils import get_logger
supplier_logger = get_logger("supplier_orders")
from models import SupplierBoardOrderLine
from models import SupplierBoardSection, SupplierBoardCardSection
from tools.supplier_board_sections import rich_text, validate_section, section_colors
from tools.supplier_card_files import card_payload, card_metadata, validate_attachments
from models import SupplierBoardAttachment, ActivityPhoto, ActivityAttachment
import re
from tools.supplier_card_history import snapshot as history_snapshot, record as record_history
from models import SupplierCardEvent


supplier_orders_bp = Blueprint("supplier_orders", __name__, template_folder="../templates")

MIN_SUPPLIER_ORDERS_ROLE = "office"


def _supplier_section_dict(item):
    content, plain = rich_text(item.content_html)
    return dict(section_id=item.section_id, name=item.section.name, content_html=content, text=plain,
                **section_colors({}, item.section))


def _supplier_card_dict(card, supplier_names=None, activity_tasks=None):
    if supplier_names is None:
        row = db.session.query(BusinessRegistry.display_name).filter_by(id=card.supplier_id).first() if card.supplier_id else None
        supplier_names = {card.supplier_id: row[0]} if row else {}
    return dict(id=card.id, column_id=card.column_id, supplier_id=card.supplier_id,
                supplier_name=supplier_names.get(card.supplier_id),
                title=card.title, notes=card.notes or "", reference=card.reference or "",
                order_text=card.order_text or '', transmission_notes=card.transmission_notes or '',
                cash_on_delivery=card.cash_on_delivery, payment_terms=card.payment_terms or '',
                payment_terms_other=card.payment_terms_other or '',
                payment_date=card.payment_date.isoformat() if card.payment_date else '',
                order_kind='external' if card.is_external_order else ('generated' if card.order_group_id or card.order_pdf_filename or card.order_lines or card.is_draft or card.order_confirmed_at else 'manual'),
                activity_tasks=activity_tasks or [],
                attachments=[dict(id=a.id, filename=a.filename, mimetype=a.mimetype, size=a.size,
                    url=url_for('supplier_orders.card_attachment', card_id=card.id, attachment_id=a.id)) for a in card.attachments],
                expected_date=card.expected_date.isoformat() if card.expected_date else "",
                is_archived=card.is_archived,
                order_group_id=card.order_group_id,is_draft=card.is_draft,order_revision=card.order_revision,
                sections=[_supplier_section_dict(item)
                          for item in sorted(card.sections, key=lambda item: (item.section.order_index, item.section_id))],
                order_edit_url=url_for('supplier_orders.index',group_id=card.order_group_id,order_id=card.id,modal='order') if card.order_group_id and not card.is_external_order else None,
                order_pdf_url=url_for('supplier_orders.order_pdf', card_id=card.id) if card.order_pdf_filename and not card.is_draft else None,
                order_pdf_filename=card.order_pdf_filename if not card.is_draft else None,
                order_lines=[dict(matrix_code=line.matrix_code, description=line.description,
                                  subgroup_name=line.subgroup_name or "", quantity=line.quantity,
                                  supplier_code=line.supplier_code or '',order_description=line.order_description or '',
                                  stock_at_order=line.stock_at_order) for line in card.order_lines])


@supplier_orders_bp.get("/board")
@role_required("office")
def board():
    return render_template("supplier_orders/board.html")


@supplier_orders_bp.get('/api/board/cards/<int:card_id>/history')
@role_required('office')
def card_history(card_id):
    # Events remain readable by identifier after a card has been deleted.
    from flask import abort
    from datetime import timezone
    if db.session.query(SupplierBoardCard.id).filter_by(id=card_id).first() is None and not SupplierCardEvent.query.filter_by(card_id=card_id).first():
        abort(404)
    page = max(1, request.args.get('page', 1, type=int))
    rows = SupplierCardEvent.query.filter_by(card_id=card_id).order_by(
        SupplierCardEvent.created_at.desc(), SupplierCardEvent.id.desc()).offset((page-1)*50).limit(51).all()
    response = jsonify(ok=True, page=page, has_more=len(rows)>50, events=[dict(
        id=row.id, action=row.action, actor=row.actor_name, actor_id=row.actor_id,
        at=row.created_at.replace(tzinfo=timezone.utc).isoformat(), changes=row.changes)
        for row in rows[:50]])
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@supplier_orders_bp.get("/api/board")
@role_required("office")
def board_data():
    columns = SupplierBoardColumn.query.order_by(SupplierBoardColumn.order_index, SupplierBoardColumn.id).all()
    query = SupplierBoardCard.query.options(selectinload(SupplierBoardCard.order_lines),
        selectinload(SupplierBoardCard.sections).selectinload(SupplierBoardCardSection.section))
    if request.args.get("archived") != "1":
        query = query.filter_by(is_archived=False)
    cards = query.order_by(SupplierBoardCard.expected_date.asc().nullslast(), SupplierBoardCard.id.desc()).all()
    supplier_ids = {card.supplier_id for card in cards if card.supplier_id}
    supplier_names = dict(db.session.query(BusinessRegistry.id, BusinessRegistry.display_name).filter(BusinessRegistry.id.in_(supplier_ids)).all()) if supplier_ids else {}
    card_ids={card.id for card in cards}
    arrivals=SupplierArrival.query.filter(SupplierArrival.card_id.in_(card_ids)).order_by(
        SupplierArrival.created_at.desc(),SupplierArrival.id.desc()).all() if card_ids else []
    latest_arrival_by_card={}
    for arrival in arrivals: latest_arrival_by_card.setdefault(arrival.card_id,arrival)
    lot_photos = {}
    for model, file_kind in [(ActivityPhoto, 'photos'), (ActivityAttachment, 'attachments')]:
        files = db.session.query(model, SupplierArrival.card_id, SupplierArrival.received_on, OperationalActivity.cycle).join(
            OperationalActivity, model.activity_id == OperationalActivity.id).join(
            SupplierArrival, OperationalActivity.arrival_id == SupplierArrival.id).filter(
            SupplierArrival.card_id.in_(card_ids), OperationalActivity.kind == 'lots')
        if model is ActivityAttachment:
            files = files.filter(ActivityAttachment.purpose == 'result', ActivityAttachment.mimetype.like('image/%'))
        for item, card_id, received_on, cycle in files.order_by(SupplierArrival.id, model.id):
            lot_photos.setdefault(card_id, []).append(dict(
                id=f'{file_kind}-{item.id}', label=item.label if file_kind == 'photos' else item.filename,
                received_on=received_on.isoformat(), previous_cycle=item.cycle != cycle,
                url=url_for('supplier_orders.lot_photo', card_id=card_id, file_kind=file_kind, file_id=item.id)))
    arrival_ids={arrival.id for arrival in latest_arrival_by_card.values()}
    tasks_by_arrival={}
    if arrival_ids:
        tasks=OperationalActivity.query.filter(OperationalActivity.arrival_id.in_(arrival_ids)).options(
            selectinload(OperationalActivity.owner)).order_by(OperationalActivity.id.asc()).all()
        for task in tasks:
            tasks_by_arrival.setdefault(task.arrival_id,[]).append(dict(
                id=task.id,kind=task.kind,title=task.title,status=task.status,
                owner=' '.join(filter(None,[task.owner.name,task.owner.surname])) if task.owner_id and task.owner else None,
            ))
    return jsonify(ok=True, columns=[dict(id=c.id, name=c.name, is_terminal=c.is_terminal) for c in columns],
                   cards=[dict(_supplier_card_dict(card, supplier_names, tasks_by_arrival.get(latest_arrival_by_card.get(card.id).id, []) if card.id in latest_arrival_by_card else []), lot_photos=lot_photos.get(card.id, [])) for card in cards], sections=_section_definitions())


@supplier_orders_bp.get('/api/board/cards/<int:card_id>/lots/<file_kind>/<int:file_id>')
@role_required('office')
def lot_photo(card_id, file_kind, file_id):
    from flask import abort
    from tools.activity_photos import photo_path
    model = {'photos': ActivityPhoto, 'attachments': ActivityAttachment}.get(file_kind)
    if model is None: abort(404)
    item = model.query.join(OperationalActivity, model.activity_id == OperationalActivity.id).join(
        SupplierArrival, OperationalActivity.arrival_id == SupplierArrival.id).filter(
        model.id == file_id, SupplierArrival.card_id == card_id, OperationalActivity.kind == 'lots').first_or_404()
    if model is ActivityPhoto:
        path = photo_path(item.storage_name)
        if not path.is_file(): abort(404)
        response = send_file(path, mimetype='image/jpeg', max_age=0)
    else:
        if item.purpose != 'result' or not item.mimetype.startswith('image/'): abort(404)
        response = send_file(BytesIO(item.content), mimetype=item.mimetype, download_name=item.filename, max_age=0)
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


def _section_definitions():
    counts = dict(db.session.query(SupplierBoardCardSection.section_id, func.count(SupplierBoardCardSection.id))
                  .group_by(SupplierBoardCardSection.section_id).all())
    return [dict(id=row.id, name=row.name, order_index=row.order_index, revision=row.revision,
                 card_count=counts.get(row.id, 0), **section_colors({}, row)) for row in SupplierBoardSection.query
            .order_by(SupplierBoardSection.order_index, SupplierBoardSection.id).all()]


@supplier_orders_bp.route('/api/board/sections', methods=['GET', 'POST'])
@supplier_orders_bp.route('/api/board/sections/<int:section_id>', methods=['PUT', 'DELETE'])
@role_required("office")
def board_sections(section_id=None):
    if request.method == 'GET': return jsonify(ok=True, sections=_section_definitions())
    payload = request.get_json(silent=True)
    row = SupplierBoardSection.query.filter_by(id=section_id).with_for_update().first() if section_id else None
    if section_id and row is None: return jsonify(ok=False, error='Sezione non trovata.'), 404
    if row and (not isinstance(payload, dict) or type(payload.get('revision')) is not int
                or payload['revision'] != row.revision):
        return jsonify(ok=False, error='La sezione e\' stata modificata. Aggiorna la configurazione.'), 409
    if request.method == 'DELETE':
        ids = db.session.query(SupplierBoardCardSection.card_id).filter_by(section_id=section_id)
        SupplierBoardCard.query.filter(SupplierBoardCard.id.in_(ids)).order_by(SupplierBoardCard.id).with_for_update().all()
        count = SupplierBoardCardSection.query.filter_by(section_id=row.id).count()
        if (not isinstance(payload, dict) or payload.get('confirm') is not True
                or type(payload.get('card_count')) is not int or payload['card_count'] != count):
            return jsonify(ok=False, error='Conferma la cancellazione e il numero aggiornato di schede coinvolte.'), 409
        affected = db.session.query(SupplierBoardCardSection.card_id).filter_by(section_id=row.id)
        SupplierBoardCard.query.filter(SupplierBoardCard.id.in_(affected)).update(
            {SupplierBoardCard.order_revision: SupplierBoardCard.order_revision + 1}, synchronize_session=False)
        cards = SupplierBoardCard.query.join(SupplierBoardCardSection).filter(SupplierBoardCardSection.section_id == row.id).all()
        for card in cards:
            record_history(card, 'Sezione eliminata dalla configurazione',
                           {'Sezione':dict(nome=row.name, testo=next(s.content_html for s in card.sections if s.section_id==row.id))}, {})
        db.session.delete(row); db.session.commit()
        return jsonify(ok=True, sections=_section_definitions())
    try:
        name, position = validate_section(payload)
        previous = dict(nome=row.name, posizione=row.order_index, **section_colors({}, row)) if row else None
        colors = section_colors(payload, row)
        duplicate = SupplierBoardSection.query.filter(func.lower(SupplierBoardSection.name) == name.lower())
        if row: duplicate = duplicate.filter(SupplierBoardSection.id != row.id)
        if duplicate.first(): raise ValueError('Esiste gia\' una sezione con questo nome.')
        if row is None:
            if SupplierBoardSection.query.count() >= 100: raise ValueError('Sono consentite al massimo 100 sezioni.')
            row = SupplierBoardSection(revision=1); db.session.add(row)
        else: row.revision += 1
        row.name = name; row.order_index = position
        for key, value in colors.items(): setattr(row, key, value)
        updated = dict(nome=row.name, posizione=row.order_index, **colors)
        if previous is not None and previous != updated:
            for card in SupplierBoardCard.query.join(SupplierBoardCardSection).filter(SupplierBoardCardSection.section_id==row.id).all():
                record_history(card, 'Configurazione sezione modificata', {'Sezione':previous}, {'Sezione':updated})
        db.session.commit()
    except ValueError as exc:
        db.session.rollback(); return jsonify(ok=False, error=str(exc)), 400
    except IntegrityError:
        db.session.rollback(); return jsonify(ok=False, error='Nome sezione gia\' presente. Aggiorna la configurazione.'), 409
    return jsonify(ok=True, sections=_section_definitions()), 201 if not section_id else 200


def _validated_card_sections(payload):
    if 'sections' not in payload: return None
    if not isinstance(payload['sections'], dict) or len(payload['sections']) > 100:
        raise ValueError('Sezioni della scheda non valide.')
    texts = {}
    for key, value in payload['sections'].items():
        if (not isinstance(key, str) or len(key) > 10 or not key.isascii() or not key.isdecimal()
                or not 0 < int(key) <= 2147483647 or str(int(key)) != key):
            raise ValueError('Sezione non valida.')
        texts[int(key)] = rich_text(value)[0]
    # All section mutations lock definitions before cards, in stable ID order.
    # Deletion cannot race a save or invert the FK lock acquisition order.
    valid = {row.id for row in SupplierBoardSection.query.filter(
        SupplierBoardSection.id.in_(texts)).order_by(SupplierBoardSection.id).with_for_update().all()} if texts else set()
    if valid != set(texts): raise ValueError('Una sezione non e\' piu\' disponibile. Aggiorna la bacheca.')
    return texts


@supplier_orders_bp.route("/api/board/cards", methods=["POST"])
@supplier_orders_bp.route("/api/board/cards/<int:card_id>", methods=["PUT"])
@role_required("office")
def board_save_card(card_id=None):
    return _save_card(card_id)


def _save_card(card_id=None, external_group=None, external_key=None):
    try:
        payload = card_payload()
        section_texts = _validated_card_sections(payload)
    except ValueError as exc:
        db.session.rollback()
        return jsonify(ok=False, error=str(exc)), 400
    card = SupplierBoardCard.query.filter_by(id=card_id).with_for_update().first() if card_id else SupplierBoardCard()
    if card_id and card is None:
        return jsonify(ok=False, error="Scheda non trovata"), 404
    protected_change = request.mimetype == 'multipart/form-data' or any(key in payload for key in (
        'order_text', 'transmission_notes', 'cash_on_delivery', 'payment_terms', 'payment_terms_other', 'payment_date', 'remove_attachment_ids'))
    if card_id and (('revision' in payload or protected_change) and (type(payload.get('revision')) is not int or payload['revision'] != card.order_revision)):
        db.session.rollback()
        return jsonify(ok=False, error='La scheda e\' stata modificata. Riaprila dalla bacheca aggiornata.'), 409
    try:
        metadata = card_metadata(payload, card)
        retained, additions = validate_attachments(payload, card)
        title = payload.get("title", card.title or "")
        notes = payload.get("notes", card.notes or "")
        reference = payload.get("reference", card.reference or "")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
            raise ValueError("Inserisci un titolo (massimo 200 caratteri).")
        if not isinstance(notes, str) or len(notes) > 40000 or not isinstance(reference, str) or len(reference) > 160:
            raise ValueError("Note o riferimento troppo lunghi.")
        column_id = payload.get("column_id", card.column_id)
        if type(column_id) is not int or db.session.get(SupplierBoardColumn, column_id) is None:
            raise ValueError("Seleziona una colonna valida.")
        supplier_id = payload.get("supplier_id", card.supplier_id)
        if supplier_id is not None and (type(supplier_id) is not int or db.session.query(BusinessRegistry.id).filter_by(id=supplier_id, kind="supplier", is_active=True).first() is None):
            raise ValueError("Seleziona un fornitore attivo della Rubrica.")
        expected = payload.get("expected_date", card.expected_date.isoformat() if card.expected_date else "")
        expected_date = date.fromisoformat(expected) if expected else None
        archived = payload.get("is_archived", card.is_archived or False)
        if type(archived) is not bool:
            raise ValueError("Archiviazione non valida.")
        if (card.order_group_id or card.order_pdf_filename or card.order_lines) and not card.is_external_order and card.title != title.strip():
            raise ValueError('Usa Modifica ordine per cambiare il titolo e aggiornare il PDF.')
    except (ValueError, TypeError) as exc:
        db.session.rollback()
        return jsonify(ok=False, error=str(exc) if isinstance(exc, ValueError) else "Dati scheda non validi"), 400
    before = history_snapshot(card) if card_id else {}
    for key, value in metadata.items():
        setattr(card, key, value)
    card.attachments = retained + additions
    if external_group:
        card.is_external_order = True
        card.order_group_id = external_group.id
        card.order_key = external_key
    card.title = title.strip(); card.notes = notes.strip(); card.reference = reference.strip()
    card.column_id = column_id; card.supplier_id = supplier_id; card.expected_date = expected_date; card.is_archived = archived
    if section_texts is not None:
        existing = {item.section_id: item for item in card.sections}
        for section_id, content in section_texts.items():
            item = existing.get(section_id)
            if not content:
                if item: card.sections.remove(item)
            elif item: item.content_html = content
            else: card.sections.append(SupplierBoardCardSection(section_id=section_id, content_html=content))
    if card_id:
        card.order_revision += 1
    db.session.add(card)
    try:
        db.session.flush()
        record_history(card, 'Scheda modificata' if card_id else 'Scheda creata', before)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if external_key:
            existing = SupplierBoardCard.query.filter_by(order_key=external_key).first()
            if existing and existing.is_external_order and existing.order_group_id == external_group.id:
                return jsonify(ok=True, card=_supplier_card_dict(existing), replayed=True,
                               board_url=url_for('supplier_orders.board', card_id=existing.id)), 200
        return jsonify(ok=False, error='Le sezioni sono cambiate durante il salvataggio. Aggiorna la bacheca.'), 409
    except Exception:
        db.session.rollback()
        supplier_logger.exception('Salvataggio scheda fornitore non riuscito')
        return jsonify(ok=False, error='Salvataggio non riuscito. Riprova: i dati precedenti restano disponibili.'), 500
    if external_group:
        return jsonify(ok=True, card=_supplier_card_dict(card), replayed=False,
                       board_url=url_for('supplier_orders.board', card_id=card.id)), 201
    return jsonify(ok=True, card=_supplier_card_dict(card)), 200 if card_id else 201


@supplier_orders_bp.post('/groups/<int:group_id>/external-orders')
@role_required("office")
def external_order(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    try:
        payload = card_payload()
        key = payload.get('client_key')
        if not isinstance(key, str) or not re.fullmatch(r'[a-zA-Z0-9-]{16,64}', key):
            raise ValueError('Chiave richiesta non valida.')
    except ValueError as exc:
        return jsonify(ok=False, error=str(exc)), 400
    existing = SupplierBoardCard.query.filter_by(order_key=key).first()
    if existing:
        if not existing.is_external_order or existing.order_group_id != group.id:
            return jsonify(ok=False, error='Chiave richiesta gia\' utilizzata per un altro ordine.'), 409
        return jsonify(ok=True, card=_supplier_card_dict(existing), replayed=True,
                       board_url=url_for('supplier_orders.board', card_id=existing.id)), 200
    return _save_card(external_group=group, external_key=key)


@supplier_orders_bp.get('/api/board/cards/<int:card_id>/attachments/<int:attachment_id>')
@role_required("office")
def card_attachment(card_id, attachment_id):
    attachment = SupplierBoardAttachment.query.filter_by(id=attachment_id, card_id=card_id).first_or_404()
    response = send_file(BytesIO(attachment.content), mimetype=attachment.mimetype,
                         download_name=attachment.filename, as_attachment=True, max_age=0)
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@supplier_orders_bp.get('/api/board/cards/<int:card_id>/order-pdf')
@role_required("office")
def order_pdf(card_id):
    card = SupplierBoardCard.query.get_or_404(card_id)
    if card.is_draft or not card.order_pdf_filename or not card.order_pdf:
        return jsonify(ok=False, error='PDF ordine non disponibile.'), 404
    response = send_file(BytesIO(card.order_pdf), mimetype='application/pdf',
                     download_name=card.order_pdf_filename, as_attachment=request.args.get('download') == '1',
                     max_age=0)
    response.headers['Cache-Control']='private, no-store'
    return response


def _variant_root(cod_art: str) -> str:
    code = (cod_art or "").strip()
    if "-" not in code:
        return code
    root, suffix = code.rsplit("-", 1)
    if suffix.isdigit() and (
        len(suffix) == 2
        or (len(suffix) == 4 and suffix.startswith(("19", "20")))
    ):
        return root
    return code


def _variant_sort_key(cod_art: str) -> tuple[int, str]:
    code = (cod_art or "").strip()
    suffix = code.rsplit("-", 1)[-1] if "-" in code else ""
    if suffix.isdigit() and len(suffix) == 2:
        value = int(suffix)
        return ((1900 if value >= 70 else 2000) + value, code)
    if suffix.isdigit() and len(suffix) == 4:
        return (int(suffix), code)
    return (0, code)


def _article_label(article: Articoli | None, fallback: str = "") -> str:
    if not article:
        return fallback
    parts = [
        (article.descrizione or "").strip(),
        (article.descrizione_aggiuntiva or "").strip(),
    ]
    label = " - ".join(part for part in parts if part)
    return label or article.cod_art


def _base_description(label: str) -> str:
    text = (label or "").strip()
    return " ".join(part for part in text.split() if not (len(part) == 4 and part.isdigit() and part.startswith(("19", "20"))))


def _stock_map(codes: list[str]) -> dict[str, int]:
    if not codes:
        return {}
    rows = (
        db.session.query(Giacenza.cod_art, func.coalesce(Giacenza.giac_neg, 0) + func.coalesce(Giacenza.giac_www, 0))
        .filter(Giacenza.cod_art.in_(codes))
        .all()
    )
    return {str(code): int(qty or 0) for code, qty in rows if code}


def _expanded_articles_for_group(group: SupplierOrderGroup) -> list[dict]:
    selected_codes = [item.cod_art for item in group.items]
    roots = sorted({_variant_root(code) for code in selected_codes if code})
    if not roots:
        return []

    filters = []
    for root in roots:
        filters.append(Articoli.cod_art == root)
        filters.append(Articoli.cod_art.like(f"{root}-%"))

    articles = (
        Articoli.query
        .filter(or_(*filters))
        .order_by(Articoli.descrizione.asc(), Articoli.cod_art.asc())
        .all()
    )
    stock = _stock_map([article.cod_art for article in articles])
    selected_roots = {_variant_root(code) for code in selected_codes}

    custom_names = {item.matrix_code: item.display_name for item in group.matrix_names}
    product_settings = {item.matrix_code:item for item in getattr(group,'product_settings',[])}
    subgroup_map = {item.matrix_code: item.subgroup_id for item in getattr(group, "subgroup_matrices", [])}
    grouped: dict[str, dict] = {}
    for article in articles:
        root = _variant_root(article.cod_art)
        label = _article_label(article)
        if root not in grouped:
            grouped[root] = {
                "root": root,
                "subgroup_id": subgroup_map.get(root),
                "supplier_code": product_settings[root].supplier_code if root in product_settings else '',
                "order_description": product_settings[root].order_description if root in product_settings else '',
                "description": "",
                "default_description": "",
                "custom_description": custom_names.get(root),
                "stock": 0,
                "selected_count": 0,
                "variants": [],
            }
        variant = {
            "cod_art": article.cod_art,
            "root": root,
            "description": label,
            "stock": stock.get(article.cod_art, 0),
            "source_selected": article.cod_art in selected_codes,
            "expanded_from_group": root in selected_roots and article.cod_art not in selected_codes,
        }
        grouped[root]["stock"] += variant["stock"]
        grouped[root]["selected_count"] += 1 if variant["source_selected"] else 0
        grouped[root]["variants"].append(variant)

    for row in grouped.values():
        latest_variant = max(row["variants"], key=lambda variant: _variant_sort_key(variant["cod_art"]))
        row["default_description"] = latest_variant["description"]
        row["description"] = row["custom_description"] or row["default_description"]

    return sorted(grouped.values(), key=lambda row: (row["description"] or "", row["root"]))


@supplier_orders_bp.get("/")
@role_required("office")
def index():
    active_group_id = request.args.get("group_id", type=int)
    modal_action = (request.args.get("modal") or "").strip()
    groups = (
        SupplierOrderGroup.query
        .order_by(SupplierOrderGroup.is_active.desc(), SupplierOrderGroup.name.asc())
        .all()
    )
    group_cards = [
        {
            "group": group,
            "operational_rows": _expanded_articles_for_group(group),
        }
        for group in groups
    ]
    for card in group_cards:
        rows = card["operational_rows"]
        sections = [dict(name=subgroup.name, rows=[row for row in rows if row["subgroup_id"] == subgroup.id]) for subgroup in card["group"].subgroups]
        unassigned = [row for row in rows if row["subgroup_id"] is None]
        if unassigned:
            sections.append(dict(name="Senza sottogruppo" if card["group"].subgroups else "", rows=unassigned))
        card["stock_sections"] = [dict(section, stock=sum(row["stock"] for row in section["rows"])) for section in sections if section["rows"]]
    return render_template(
        "supplier_orders/index.html",
        group_cards=group_cards,
        active_group_id=active_group_id,
        modal_action=modal_action,
        active_order_id=request.args.get('order_id',type=int),
        order_columns=SupplierBoardColumn.query.order_by(SupplierBoardColumn.is_terminal, SupplierBoardColumn.order_index, SupplierBoardColumn.id).all(),
    )


@supplier_orders_bp.post("/groups/<int:group_id>/orders")
@role_required("office")
def create_group_order(group_id):
    from tools.supplier_order_workflow import save_order,OrderConflict
    group = SupplierOrderGroup.query.get_or_404(group_id)
    payload = request.get_json(silent=True)
    if not isinstance(payload,dict):return jsonify(ok=False,error="Dati ordine non validi."),400
    try:
        card,replayed=save_order(group,payload,_expanded_articles_for_group(group))
        db.session.commit()
        return jsonify(ok=True,card=_supplier_card_dict(card),replayed=replayed),200 if payload.get('card_id') or replayed else 201
    except OrderConflict as error:
        db.session.rollback()
        return jsonify(ok=False,error=str(error),conflict=True),409
    except ValueError as error:
        db.session.rollback()
        return jsonify(ok=False,error=str(error)),400
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Salvataggio ordine fornitore non riuscito')
        return jsonify(ok=False,error='Non riesco a salvare l\'ordine. La versione precedente resta disponibile: riprova.'),500


@supplier_orders_bp.get('/groups/<int:group_id>/order-editor')
@role_required("office")
def group_order_editor(group_id):
    from tools.supplier_order_workflow import order_rows
    from models import Importazione
    group=SupplierOrderGroup.query.get_or_404(group_id)
    card_id=request.args.get('card_id',type=int)
    if card_id:
        card=SupplierBoardCard.query.get_or_404(card_id)
        if card.is_external_order:return jsonify(ok=False,error='Modifica questo ordine esterno dalla scheda della bacheca.'),400
        if card.order_group_id!=group.id:return jsonify(ok=False,error='Ordine appartenente a un altro gruppo.'),400
    else:
        card=SupplierBoardCard.query.filter_by(order_group_id=group.id,is_draft=True,is_archived=False).order_by(SupplierBoardCard.updated_at.desc(),SupplierBoardCard.id.desc()).first()
    rows=order_rows(group,_expanded_articles_for_group(group),card)
    latest=Importazione.query.filter_by(modulo='giacenze',esito=True).order_by(Importazione.timestamp.desc()).first()
    return jsonify(ok=True,card=_supplier_card_dict(card) if card else None,rows=list(rows.values()),
        group=dict(id=group.id,name=group.name),subgroups=[dict(id=row.id,name=row.name) for row in group.subgroups],
        stock_updated_at=latest.timestamp.isoformat() if latest else None)


@supplier_orders_bp.delete('/api/board/cards/<int:card_id>')
@role_required("office")
def board_delete_card(card_id):
    card=SupplierBoardCard.query.filter_by(id=card_id).with_for_update().first_or_404()
    record_history(card, 'Scheda eliminata', history_snapshot(card), {})
    db.session.delete(card);db.session.commit()
    return jsonify(ok=True)


@supplier_orders_bp.post("/groups")
@role_required("office")
def create_group():
    name = (request.form.get("name") or "").strip()
    notes = (request.form.get("notes") or "").strip() or None
    if not name:
        return redirect(url_for("supplier_orders.index"))

    existing = SupplierOrderGroup.query.filter(func.lower(SupplierOrderGroup.name) == name.lower()).first()
    if existing:
        existing.is_active = True
        existing.notes = notes if notes is not None else existing.notes
        db.session.commit()
        return redirect(url_for("supplier_orders.index", group_id=existing.id, modal="manage"))

    group = SupplierOrderGroup(
        name=name,
        notes=notes,
        created_by_user_id=current_user.id if current_user.is_authenticated else None,
    )
    db.session.add(group)
    db.session.commit()
    return redirect(url_for("supplier_orders.index", group_id=group.id, modal="manage"))


@supplier_orders_bp.post("/groups/<int:group_id>/update")
@role_required("office")
def update_group(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    group.name = (request.form.get("name") or group.name).strip()
    group.notes = (request.form.get("notes") or "").strip() or None
    group.is_active = request.form.get("is_active") == "1"
    db.session.commit()
    return redirect(url_for("supplier_orders.index", group_id=group.id))


@supplier_orders_bp.post("/groups/<int:group_id>/delete")
@role_required("office")
def delete_group(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    db.session.delete(group)
    db.session.commit()
    return redirect(url_for("supplier_orders.index"))


@supplier_orders_bp.get("/groups/<int:group_id>/items")
@role_required("office")
def group_items(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    subgroup_map = {row.matrix_code: row.subgroup_id for row in group.subgroup_matrices}
    product_settings = {row.matrix_code:row for row in group.product_settings}
    items = sorted(
        (
            {
                "cod_art": item.cod_art,
                "description": _article_label(item.article, item.cod_art),
                "root": _variant_root(item.cod_art),
                "supplier_code": product_settings[_variant_root(item.cod_art)].supplier_code if _variant_root(item.cod_art) in product_settings else "",
                "order_description": product_settings[_variant_root(item.cod_art)].order_description if _variant_root(item.cod_art) in product_settings else "",
                "subgroup_id": subgroup_map.get(_variant_root(item.cod_art)),
            }
            for item in group.items
        ),
        key=lambda item: ((item["description"] or "").lower(), item["cod_art"].lower()),
    )
    return jsonify({"ok": True, "group": {"id": group.id, "name": group.name}, "items": items,
                    "subgroups": [dict(id=row.id, name=row.name) for row in group.subgroups]})


@supplier_orders_bp.route("/groups/<int:group_id>/subgroups", methods=["POST"])
@supplier_orders_bp.route("/groups/<int:group_id>/subgroups/<int:subgroup_id>", methods=["PUT", "DELETE"])
@role_required("office")
def save_subgroup(group_id, subgroup_id=None):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    subgroup = SupplierOrderSubgroup.query.filter_by(group_id=group.id, id=subgroup_id).first_or_404() if subgroup_id else None
    if request.method == "DELETE":
        db.session.delete(subgroup)
        db.session.commit()
        return jsonify(ok=True)
    payload = request.get_json(silent=True)
    name = payload.get("name") if isinstance(payload, dict) else None
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 160:
        return jsonify(ok=False, error="Inserisci un nome di massimo 160 caratteri."), 400
    name = name.strip()
    existing = SupplierOrderSubgroup.query.filter_by(group_id=group.id).filter(func.lower(SupplierOrderSubgroup.name) == name.lower()).first()
    if existing and (not subgroup or existing.id != subgroup.id):
        return jsonify(ok=False, error="Questo sottogruppo esiste gia'."), 400
    if subgroup is None:
        subgroup = SupplierOrderSubgroup(group_id=group.id)
    subgroup.name = name
    db.session.add(subgroup); db.session.commit()
    return jsonify(ok=True, subgroup=dict(id=subgroup.id, name=subgroup.name))


@supplier_orders_bp.post("/groups/<int:group_id>/subgroup-assignment")
@role_required("office")
def assign_subgroup(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(ok=False, error="Dati non validi."), 400
    codes = payload.get("codes")
    if not isinstance(codes, list) or not codes or any(not isinstance(code, str) for code in codes):
        return jsonify(ok=False, error="Seleziona i prodotti del gruppo."), 400
    selected = {item.cod_art for item in group.items}
    if not set(codes).issubset(selected):
        return jsonify(ok=False, error="Alcuni prodotti non appartengono al gruppo."), 400
    subgroup_id = payload.get("subgroup_id")
    if subgroup_id is not None and (type(subgroup_id) is not int or SupplierOrderSubgroup.query.filter_by(id=subgroup_id, group_id=group.id).first() is None):
        return jsonify(ok=False, error="Sottogruppo non valido per questo gruppo."), 400
    roots = {_variant_root(code) for code in codes}
    assignments = {row.matrix_code: row for row in group.subgroup_matrices}
    for root in roots:
        row = assignments.get(root)
        if subgroup_id is None:
            if row: db.session.delete(row)
        elif row:
            row.subgroup_id = subgroup_id
        else:
            db.session.add(SupplierOrderSubgroupMatrix(group_id=group.id, subgroup_id=subgroup_id, matrix_code=root))
    db.session.commit()
    return jsonify(ok=True, assigned=len(roots))


@supplier_orders_bp.post("/groups/<int:group_id>/items/batch")
@role_required("office")
def update_group_items(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    payload = request.get_json(silent=True) or {}
    add_codes = {str(code).strip() for code in (payload.get("add_codes") or []) if str(code).strip()}
    remove_codes = {str(code).strip() for code in (payload.get("remove_codes") or []) if str(code).strip()}

    valid_add_codes = {
        code for (code,) in db.session.query(Articoli.cod_art).filter(Articoli.cod_art.in_(add_codes)).all()
    } if add_codes else set()
    existing = {item.cod_art: item for item in group.items}
    for code in remove_codes:
        item = existing.get(code)
        if item:
            db.session.delete(item)
    next_sort = max((item.sort_order or 0 for item in group.items), default=0)
    for code in sorted(valid_add_codes - set(existing)):
        next_sort += 10
        db.session.add(SupplierOrderGroupItem(group_id=group.id, cod_art=code, sort_order=next_sort))
    db.session.commit()
    return jsonify({"ok": True, "added": len(valid_add_codes - set(existing)), "removed": len(remove_codes & set(existing))})


@supplier_orders_bp.post("/groups/<int:group_id>/matrix-name")
@role_required("office")
def update_matrix_name(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    payload = request.get_json(silent=True) or {}
    matrix_code = (payload.get("matrix_code") or "").strip()
    display_name = (payload.get("display_name") or "").strip()
    valid_matrices = {_variant_root(item.cod_art) for item in group.items}
    if not matrix_code or matrix_code not in valid_matrices:
        return jsonify({"ok": False, "error": "Codice matrice non valido per il gruppo"}), 400

    custom_name = SupplierOrderMatrixName.query.filter_by(group_id=group.id, matrix_code=matrix_code).first()
    if display_name:
        if custom_name:
            custom_name.display_name = display_name
        else:
            db.session.add(SupplierOrderMatrixName(group_id=group.id, matrix_code=matrix_code, display_name=display_name))
    elif custom_name:
        db.session.delete(custom_name)
    db.session.commit()
    return jsonify({"ok": True, "matrix_code": matrix_code, "display_name": display_name})


@supplier_orders_bp.post("/groups/<int:group_id>/items")
@role_required("office")
def add_item(group_id):
    group = SupplierOrderGroup.query.get_or_404(group_id)
    cod_art = (request.form.get("cod_art") or "").strip()
    if not cod_art:
        return redirect(url_for("supplier_orders.index", group_id=group.id))
    article = Articoli.query.filter_by(cod_art=cod_art).first()
    if not article:
        return redirect(url_for("supplier_orders.index", group_id=group.id))

    existing = SupplierOrderGroupItem.query.filter_by(group_id=group.id, cod_art=cod_art).first()
    if not existing:
        next_sort = (db.session.query(func.coalesce(func.max(SupplierOrderGroupItem.sort_order), 0)).filter_by(group_id=group.id).scalar() or 0) + 10
        db.session.add(SupplierOrderGroupItem(group_id=group.id, cod_art=cod_art, sort_order=next_sort))
        db.session.commit()
    return redirect(url_for("supplier_orders.index", group_id=group.id))


@supplier_orders_bp.post("/groups/<int:group_id>/items/<int:item_id>/delete")
@role_required("office")
def delete_item(group_id, item_id):
    item = SupplierOrderGroupItem.query.filter_by(group_id=group_id, id=item_id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    return redirect(url_for("supplier_orders.index", group_id=group_id))


@supplier_orders_bp.get("/api/articles")
@role_required("office")
def search_articles():
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"ok": True, "items": []})

    rows = (
        Articoli.query
        .filter(or_(
            Articoli.cod_art.ilike(f"%{q}%"),
            Articoli.descrizione.ilike(f"%{q}%"),
            Articoli.descrizione_aggiuntiva.ilike(f"%{q}%"),
        ))
        .order_by(Articoli.descrizione.asc(), Articoli.cod_art.asc())
        .limit(100)
        .all()
    )
    return jsonify({
        "ok": True,
        "items": [
            {"cod_art": row.cod_art, "description": _article_label(row), "root": _variant_root(row.cod_art)}
            for row in rows
        ],
    })


@supplier_orders_bp.post('/groups/<int:group_id>/product-settings')
@role_required("office")
def product_settings(group_id):
    group=SupplierOrderGroup.query.filter_by(id=group_id).with_for_update().first_or_404()
    payload=request.get_json(silent=True)
    if not isinstance(payload,dict): return jsonify(ok=False,error='Dati non validi.'),400
    code=payload.get('matrix_code');supplier_code=payload.get('supplier_code','');description=payload.get('order_description','')
    if not isinstance(code,str) or code not in {_variant_root(item.cod_art) for item in group.items}:
        return jsonify(ok=False,error='Seleziona un prodotto del gruppo.'),400
    if not isinstance(supplier_code,str) or len(supplier_code.strip())>80 or not isinstance(description,str) or len(description.strip())>200:
        return jsonify(ok=False,error='Codice massimo 80 caratteri; descrizione massimo 200.'),400
    row=SupplierOrderProductSettings.query.filter_by(group_id=group.id,matrix_code=code).first()
    if not row: row=SupplierOrderProductSettings(group_id=group.id,matrix_code=code);db.session.add(row)
    row.supplier_code=supplier_code.strip();row.order_description=description.strip();db.session.commit()
    supplier_logger.info('Product settings saved group=%s matrix=%s actor=%s',group.id,code,current_user.id)
    return jsonify(ok=True)
