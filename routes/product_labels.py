from datetime import datetime

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import or_, and_, func
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import (Articoli, ProductLabel, ProductLabelArticle, LabelPrintItem,
                    LabelCatalogCompany, LabelCatalogKeyword, LabelArchive, Barcode)
from tools.product_labels import (base_code, normalize, clean_label, integer, classify,
                                  label_data, LINES, logger)
from tools.role_required import role_required

labels_bp = Blueprint('product_labels', __name__)


def staff_access(view):
    return login_required(role_required('staff')(view))


@labels_bp.after_request
def no_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@labels_bp.errorhandler(ValueError)
def invalid(error):
    db.session.rollback()
    return jsonify(error=str(error)), 400


@labels_bp.errorhandler(IntegrityError)
def concurrent(error):
    db.session.rollback()
    logger.warning('Conflitto etichette user=%s', current_user.id)
    return jsonify(error='Record già presente o modificato da un altro operatore. Ricarica i dati.'), 409


def payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError('Dati non validi.')
    return data


@labels_bp.get('')
@staff_access
def index():
    logger.info('Apertura stampa etichette user=%s', current_user.id)
    return render_template('product_labels/index.html')


@labels_bp.get('/api/article/<path:code>')
@staff_access
def article(code):
    item = Articoli.query.filter_by(cod_art=code).first_or_404()
    template = ProductLabel.query.filter_by(base_code=base_code(code)).first()
    price = item.prezzo_3
    return jsonify(article=dict(code=code, name=item.descrizione, detail=item.descrizione_aggiuntiva,
                                base_code=base_code(code), current_price=str(price) if price is not None else ''),
                   label=label_data(template) if template else None,
                   revision=template.revision if template else 0)


@labels_bp.get('/api/archive')
@staff_access
def archive():
    query = (request.args.get('q') or '').strip()[:160]
    if len(query) < 2:
        return jsonify(rows=[])
    pattern = '%' + query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    barcode_match = db.session.query(Barcode.id).join(Articoli, or_(
        Barcode.id_art == Articoli.id_art,
        and_(Barcode.id_art.is_(None), Barcode.cod_art == Articoli.cod_art),
    )).join(ProductLabelArticle, ProductLabelArticle.article_code == Articoli.cod_art).filter(
        Barcode.cod_bar == query, ProductLabelArticle.label_id == ProductLabel.id).exists()
    saved = ProductLabel.query.filter(or_(barcode_match,
        ProductLabel.base_code.ilike(pattern, escape='\\'),
        *[getattr(ProductLabel, key).ilike(pattern, escape='\\') for key in LINES]
    )).order_by(ProductLabel.id).limit(20).all()
    historical = LabelArchive.query.filter(or_(*[
        getattr(LabelArchive, key).ilike(pattern, escape='\\') for key in LINES
    ])).order_by(LabelArchive.source_row).limit(20 - len(saved)).all() if len(saved) < 20 else []
    return jsonify(rows=[dict(id=row.id, source='saved', **label_data(row)) for row in saved] +
                        [dict(id=row.id, source='archive', source_row=row.source_row, **label_data(row)) for row in historical])


@labels_bp.post('/api/classify')
@staff_access
def classification():
    data = payload()
    lines = {key: str(data.get(key, ''))[:255] for key in LINES}
    layout, matches = classify(lines)
    return jsonify(layout=layout, matches=matches)


@labels_bp.post('/api/queue')
@staff_access
def add():
    data = payload()
    code = str(data.get('article_code') or '')
    Articoli.query.filter_by(cod_art=code).first_or_404()
    values = clean_label(data)
    copies = integer(data.get('copies'))
    count = db.session.query(func.coalesce(func.sum(LabelPrintItem.copies), 0)).filter_by(user_id=current_user.id).scalar()
    if count + copies > 50000:
        raise ValueError('La lista può contenere al massimo 50.000 copie.')
    if not isinstance(data.get('revision'), int) or isinstance(data['revision'], bool):
        raise ValueError('Revisione etichetta non valida.')
    # One family record; original selected article is always linked separately.
    template = ProductLabel.query.filter_by(base_code=base_code(code)).with_for_update().first()
    if (template.revision if template else 0) != data['revision']:
        return jsonify(error='Etichetta aggiornata da un altro operatore: ricarica il prodotto.'), 409
    if template is None:
        template = ProductLabel(base_code=base_code(code), **values)
        db.session.add(template)
    else:
        for key, value in values.items(): setattr(template, key, value)
        template.revision += 1
        template.updated_at = datetime.utcnow()
    db.session.flush()
    link = db.session.get(ProductLabelArticle, code)
    if link is None: db.session.add(ProductLabelArticle(article_code=code, label_id=template.id))
    else: link.label_id = template.id
    automatic, matches = classify(values)
    layout = data.get('layout', 'auto')
    if layout not in ('auto', 'normale', 'catalogo'):
        raise ValueError('Layout non valido.')
    effective = automatic if layout == 'auto' else layout
    item = LabelPrintItem(user_id=current_user.id, article_code=code, label_id=template.id,
                         copies=copies, layout=effective, **values)
    db.session.add(item)
    db.session.commit()
    logger.info('Etichetta salvata/in coda user=%s code=%s base=%s layout=%s copies=%s queue=%s',
                current_user.id, code, base_code(code), effective, copies, item.id)
    return jsonify(ok=True, revision=template.revision, layout=effective, automatic_layout=automatic,
                   matches=matches, item_id=item.id)


@labels_bp.get('/api/queue')
@staff_access
def queue():
    rows = LabelPrintItem.query.filter_by(user_id=current_user.id).order_by(LabelPrintItem.id).all()
    return jsonify(rows=[dict(id=row.id, article_code=row.article_code, copies=row.copies,
                             layout=row.layout, revision=row.revision, status=row.status, error=row.error, job_id=row.job_id, printer_state=row.printer_state, **label_data(row)) for row in rows])


@labels_bp.route('/api/queue/<int:item_id>', methods=['PATCH', 'DELETE'])
@staff_access
def queue_item(item_id):
    row = LabelPrintItem.query.filter_by(id=item_id, user_id=current_user.id).with_for_update().first_or_404()
    data = payload()
    if not isinstance(data.get('revision'), int) or isinstance(data['revision'], bool):
        raise ValueError('Revisione non valida.')
    if data.get('revision') != row.revision:
        return jsonify(error='Voce modificata: ricarica la lista.'), 409
    if row.status == 'printing' or (row.job_id and row.printer_state not in (7, 8, 9)):
        return jsonify(error='Lavoro gia\u2019 inviato: attendi la verifica della stampante.'), 409
    if request.method == 'DELETE':
        db.session.delete(row)
    else:
        copies = integer(data.get('copies'))
        others = db.session.query(func.coalesce(func.sum(LabelPrintItem.copies),0)).filter(
            LabelPrintItem.user_id == current_user.id, LabelPrintItem.id != row.id).scalar()
        if others + copies > 50000: raise ValueError('Massimo 50.000 copie in lista.')
        row.copies = copies
        row.revision += 1
    db.session.commit()
    logger.info('Lista etichette user=%s item=%s action=%s',current_user.id,item_id,request.method)
    return jsonify(ok=True)


@labels_bp.post('/api/queue/<int:item_id>/print')
@staff_access
def print_queue_item(item_id):
    from tools.product_label_queue import start_print
    data = payload()
    if not isinstance(data.get('revision'), int) or isinstance(data['revision'], bool):
        raise ValueError('Revisione non valida.')
    row = LabelPrintItem.query.filter_by(id=item_id, user_id=current_user.id).with_for_update().first_or_404()
    if row.revision != data['revision']:
        return jsonify(error='Voce modificata: aggiorna la lista.'), 409
    result = start_print(row)
    return jsonify(result), 200 if result['ok'] else 502


@labels_bp.post('/api/queue/process')
@staff_access
def process_print_queue():
    from tools.product_label_queue import process_queue
    completed = process_queue(current_user.id)
    return jsonify(ok=True, completed=completed)


@labels_bp.route('/api/catalog', methods=['GET', 'POST'])
@staff_access
def catalog():
    if request.method == 'POST':
        data = payload()
        value = str(data.get('value') or '').strip()
        if not value or len(value)>255 or any(ord(c)<32 for c in value): raise ValueError('Inserisci un nome valido, massimo 255 caratteri.')
        if data.get('kind') == 'company':
            db.session.add(LabelCatalogCompany(name=value))
        elif data.get('kind') == 'keyword':
            if not normalize(value).strip(): raise ValueError('Parola chiave non valida.')
            company_id = data.get('company_id')
            if company_id is not None:
                LabelCatalogCompany.query.filter_by(id=integer(company_id, maximum=2147483647), is_active=True).with_for_update().first_or_404()
            existing = LabelCatalogKeyword.query.filter_by(normalized=normalize(value)).first()
            if existing:
                existing.keyword=value;existing.company_id=company_id;existing.is_active=True
            else: db.session.add(LabelCatalogKeyword(keyword=value,normalized=normalize(value),company_id=company_id))
        else: raise ValueError('Tipo record non valido.')
        db.session.commit()
        logger.info('Catalogo etichette aggiornato user=%s kind=%s',current_user.id,data['kind'])
    return jsonify(companies=[dict(id=r.id,name=r.name,active=r.is_active) for r in LabelCatalogCompany.query.order_by(LabelCatalogCompany.name).all()],
                   keywords=[dict(id=r.id,keyword=r.keyword,company_id=r.company_id,active=r.is_active) for r in LabelCatalogKeyword.query.order_by(LabelCatalogKeyword.keyword).all()])


@labels_bp.route('/api/catalog/<kind>/<int:record_id>', methods=['PATCH', 'DELETE'])
@staff_access
def toggle_catalog(kind,record_id):
    model={'company':LabelCatalogCompany,'keyword':LabelCatalogKeyword}.get(kind)
    if model is None: raise ValueError('Tipo record non valido.')
    row=model.query.filter_by(id=record_id).with_for_update().first()
    if row is None:return jsonify(error='Record non trovato.'),404
    affected_keywords = 0
    if request.method == 'DELETE':
        if kind == 'company':
            affected_keywords = LabelCatalogKeyword.query.filter_by(company_id=row.id).delete(synchronize_session='fetch')
        db.session.delete(row)
    else:
        data=payload()
        changes = {}
        if not any(key in data for key in ('active', 'value', 'company_id')):
            raise ValueError('Nessuna modifica specificata.')
        if 'active' in data:
            if not isinstance(data['active'],bool): raise ValueError('Stato non valido.')
            changes['is_active']=data['active']
        if 'value' in data:
            value = data['value']
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 255 or any(ord(c)<32 for c in value):
                raise ValueError('Inserisci un nome valido, massimo 255 caratteri.')
            value = value.strip()
            if kind == 'company':
                changes['name'] = value
            else:
                key = normalize(value)
                if not key.strip(): raise ValueError('Parola chiave non valida.')
                changes.update(keyword=value, normalized=key)
        if 'company_id' in data:
            if kind != 'keyword': raise ValueError('Associazione non valida per un\u2019azienda.')
            company_id = data['company_id']
            if company_id is not None:
                company_id = integer(company_id, maximum=2147483647)
                company = LabelCatalogCompany.query.filter_by(id=company_id).with_for_update().first()
                if company is None: return jsonify(error='Azienda non trovata.'), 404
                if not company.is_active and row.company_id != company_id:
                    raise ValueError('Seleziona un\u2019azienda attiva.')
            changes['company_id'] = company_id
        for key, value in changes.items():
            setattr(row, key, value)
        if kind == 'company' and changes.get('is_active') is False:
            affected_keywords = LabelCatalogKeyword.query.filter_by(company_id=row.id, is_active=True).update(
                {'is_active': False}, synchronize_session='fetch')
    db.session.commit()
    logger.info('Catalogo etichette user=%s kind=%s id=%s action=%s affected_keywords=%s',
                current_user.id,kind,record_id,request.method,affected_keywords)
    return jsonify(ok=True, affected_keywords=affected_keywords)
