from datetime import datetime

from flask import Blueprint, current_app, render_template, request, jsonify, make_response
from flask_login import login_required, current_user
from sqlalchemy import and_, func, or_

from extensions import db
from models import AppVisitor, Role, User, UserRole, Articoli, Barcode
from tools.product_pricing import visible_product_price, product_price_value, format_euro, iva_compresa_price, PRICE_LIST_LABELS
from tools.role_required import role_required
from tools.log_utils import get_logger


developer_bp = Blueprint("developer", __name__)
logger = get_logger("developer")


@developer_bp.get('/prezzi-rapidi')
@login_required
@role_required('dev', configurable=False)
def quick_prices():
    logger.info('Apertura prova prezzi rapidi user=%s', current_user.id)
    response = make_response(render_template('developer/quick_prices.html'))
    response.headers['Cache-Control'] = 'no-store'
    return response


@developer_bp.get('/prezzi-rapidi/dati')
@login_required
@role_required('dev', configurable=False)
def quick_prices_data():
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


@developer_bp.get("/responsive")
@login_required
@role_required("dev")
def responsive():
    logger.info("Apertura diagnostica responsive sulla Home")
    return current_app.view_functions["home"]()


def _active_user_role_condition(now):
    return or_(
        UserRole.type == "lifetime",
        and_(
            UserRole.type == "until",
            or_(UserRole.valid_until.is_(None), UserRole.valid_until >= now),
        ),
        and_(
            UserRole.type == "period",
            UserRole.valid_from <= now,
            or_(UserRole.valid_until.is_(None), UserRole.valid_until >= now),
        ),
    )


@developer_bp.get("/dashboard")
@login_required
@role_required("dev")
def dashboard():
    now = datetime.now()
    active_condition = _active_user_role_condition(now)
    role_counts = (
        db.session.query(
            Role.name,
            Role.description,
            Role.weight,
            func.count(func.distinct(UserRole.user_id)).label("user_count"),
        )
        .outerjoin(UserRole, and_(UserRole.role_id == Role.id, active_condition))
        .group_by(Role.id, Role.name, Role.description, Role.weight)
        .order_by(Role.weight.desc(), Role.name.asc())
        .all()
    )
    active_user_ids = db.session.query(UserRole.user_id).filter(active_condition)
    users_without_active_role = User.query.filter(~User.id.in_(active_user_ids)).count()

    return render_template(
        "developer/dashboard.html",
        unique_visitors=AppVisitor.query.count(),
        total_visits=db.session.query(func.coalesce(func.sum(AppVisitor.visit_count), 0)).scalar(),
        total_users=User.query.count(),
        users_without_active_role=users_without_active_role,
        role_counts=role_counts,
    )
