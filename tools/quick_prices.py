"""Shared quick-price search; authorization stays on each route."""
from flask import request, jsonify, make_response, render_template
from flask_login import current_user
from sqlalchemy import or_
from extensions import db
from models import Articoli
from tools.product_pricing import (visible_product_price, product_price_value, format_euro,
                                   iva_compresa_price, PRICE_LIST_LABELS,
                                   selectable_price_lists)
from tools.log_utils import get_logger
from tools.article_barcodes import barcode_family_filter

logger = get_logger('quick_prices')
PRICE_LIST_DISPLAY = {
    'prezzo1': 'Listino Ho.re.ca.',
    'prezzo3': 'Listino enoteca',
    'costo': 'Costo interno',
}


def price_list_display(selected):
    return PRICE_LIST_DISPLAY.get(selected, 'Listino non disponibile')


def render_quick_prices(*, trial=False):
    logger.info('Apertura prezzi rapidi user=%s trial=%s', current_user.id, trial)
    _value, selected = visible_product_price(None, current_user)
    options = selectable_price_lists(current_user)
    response = make_response(render_template('search/quick_prices.html', trial=trial,
                                             initial_price_list=price_list_display(selected),
                                             price_list_options=options))
    response.headers['Cache-Control'] = 'no-store'
    return response


def update_quick_prices_list():
    selected = str((request.get_json(silent=True) or {}).get('price_list') or '').strip().lower()
    options = dict(selectable_price_lists(current_user))
    if selected not in options:
        return jsonify(ok=False, error='Listino non disponibile per il tuo ruolo.'), 403
    current_user.listino_prezzo = selected
    db.session.commit()
    logger.info('Cambio listino prezzi rapidi user=%s listino=%s', current_user.id, selected)
    return jsonify(ok=True, price_list=selected, price_list_label=price_list_display(selected))


def quick_prices_response():
    term = (request.args.get('q') or '').strip()
    if len(term) > 160:
        return jsonify(error='Ricerca troppo lunga.'), 400
    page = max(1, request.args.get('page', 1, type=int) or 1)
    _value, selected = visible_product_price(None, current_user)
    products, more = [], False
    barcode_search = False
    if term:
        pattern = '%' + term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        barcode_match, barcode_search = barcode_family_filter(term)
        condition = barcode_match if barcode_search else or_(
            Articoli.descrizione.ilike(pattern, escape='\\'),
            Articoli.descrizione_aggiuntiva.ilike(pattern, escape='\\'),
            Articoli.cod_art.ilike(pattern, escape='\\'),
        )
        rows = Articoli.query.filter(condition).order_by(Articoli.descrizione, Articoli.descrizione_aggiuntiva, Articoli.cod_art).offset((page-1)*20).limit(21).all()
        more = len(rows) > 20
        for article in rows[:20]:
            value = product_price_value(article, selected)
            products.append(dict(code=article.cod_art, name=article.descrizione or article.cod_art,
                detail=article.descrizione_aggiuntiva or '', price=format_euro(value),
                vat_price=format_euro(iva_compresa_price(article, selected, value))))
    logger.info('Ricerca prezzi rapidi user=%s page=%s risultati=%s more=%s', current_user.id, page, len(products), more)
    response = jsonify(products=products, page=page, has_more=more,
        price_label=PRICE_LIST_LABELS.get(selected, 'Prezzo non disponibile'), price_list=selected,
        price_list_label=price_list_display(selected),
        barcode_search=barcode_search)
    response.headers['Cache-Control'] = 'no-store'
    return response
