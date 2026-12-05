"""Shared quick-price search; authorization stays on each route."""
from flask import request, jsonify, make_response, render_template
from flask_login import current_user
from sqlalchemy import and_, or_
from extensions import db
from models import Articoli, Barcode
from tools.product_pricing import visible_product_price, product_price_value, format_euro, iva_compresa_price, PRICE_LIST_LABELS
from tools.log_utils import get_logger

logger = get_logger('quick_prices')


def render_quick_prices(*, trial=False):
    logger.info('Apertura prezzi rapidi user=%s trial=%s', current_user.id, trial)
    response = make_response(render_template('search/quick_prices.html', trial=trial))
    response.headers['Cache-Control'] = 'no-store'
    return response


def quick_prices_response():
    term = (request.args.get('q') or '').strip()
    if len(term) > 160:
        return jsonify(error='Ricerca troppo lunga.'), 400
    page = max(1, request.args.get('page', 1, type=int) or 1)
    _value, selected = visible_product_price(None, current_user)
    products, more = [], False
    if term:
        pattern = '%' + term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        # Match every barcode association; canonical id_art takes precedence.
        barcode_match = db.session.query(Barcode.id).filter(
            Barcode.cod_bar == term,
            or_(Barcode.id_art == Articoli.id_art,
                and_(Barcode.id_art.is_(None), Barcode.cod_art == Articoli.cod_art)),
        ).exists()
        rows = Articoli.query.filter(or_(
            Articoli.descrizione.ilike(pattern, escape='\\'),
            Articoli.descrizione_aggiuntiva.ilike(pattern, escape='\\'),
            Articoli.cod_art.ilike(pattern, escape='\\'), barcode_match,
        )).order_by(Articoli.descrizione, Articoli.descrizione_aggiuntiva, Articoli.cod_art).offset((page-1)*20).limit(21).all()
        more = len(rows) > 20
        for article in rows[:20]:
            value = product_price_value(article, selected)
            products.append(dict(code=article.cod_art, name=article.descrizione or article.cod_art,
                detail=article.descrizione_aggiuntiva or '', price=format_euro(value),
                vat_price=format_euro(iva_compresa_price(article, selected, value))))
    logger.info('Ricerca prezzi rapidi user=%s page=%s risultati=%s more=%s', current_user.id, page, len(products), more)
    response = jsonify(products=products, page=page, has_more=more,
        price_label=PRICE_LIST_LABELS.get(selected, 'Prezzo non disponibile'), price_list=selected)
    response.headers['Cache-Control'] = 'no-store'
    return response
