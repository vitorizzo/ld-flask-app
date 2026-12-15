"""Developer draft, with the same live named-role guard on page and API."""
from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required
from tools.role_required import role_required
from tools.cocktails import calculate, recipes
from tools.log_utils import get_logger
from tools.cocktail_catalog import CatalogError, search_online, download_recipe, recipe_photo, preview_recipe
from tools.cocktail_planning import defaults, save_defaults, plans, save_plan, delete_recipe, products_search, allowed_prices, PlanConflict
from sqlalchemy.exc import SQLAlchemyError
from extensions import db

cocktails_bp = Blueprint('cocktails', __name__)
logger = get_logger('cocktails')


@cocktails_bp.after_request
def no_store(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@cocktails_bp.errorhandler(CatalogError)
def catalog_error(error):
    return jsonify(error=str(error)), 502


@cocktails_bp.errorhandler(ValueError)
def invalid_data(error):
    db.session.rollback()
    return jsonify(error=str(error)), 409 if isinstance(error,PlanConflict) else 400


def json_data():
    data=request.get_json(silent=True)
    if not isinstance(data,dict):
        raise ValueError('Dati non validi.')
    return data


@cocktails_bp.get('/preview')
@login_required
@role_required('dev', configurable=False)
def preview():
    return jsonify(preview_recipe(request.args.get('provider_id','')))


@cocktails_bp.delete('/recipes/<recipe_id>')
@login_required
@role_required('dev', configurable=False)
def remove(recipe_id):
    delete_recipe(recipe_id)
    logger.info('Ricetta rimossa dal ricettario: %s',recipe_id)
    return jsonify(recipes=recipes())


@cocktails_bp.route('/defaults',methods=['GET','POST'])
@login_required
@role_required('dev', configurable=False)
def settings():
    return jsonify(defaults() if request.method=='GET' else save_defaults(json_data()))


@cocktails_bp.post('/plan')
@login_required
@role_required('dev', configurable=False)
def plan():
    return jsonify(save_plan(json_data()))


@cocktails_bp.get('/products')
@login_required
@role_required('dev', configurable=False)
def products():
    return jsonify(products_search(request.args.get('q',''),min(1000,max(1,request.args.get('page',1,type=int) or 1)),request.args.get('basis','costo')))


@cocktails_bp.errorhandler(SQLAlchemyError)
def archive_error(error):
    db.session.rollback()
    logger.error('Archivio cocktail non disponibile: %s', type(error).__name__)
    return jsonify(error='Archivio cocktail non disponibile. Riprova tra poco.'), 503


@cocktails_bp.get('/online')
@login_required
@role_required('dev', configurable=False)
def online():
    try:
        return jsonify(results=search_online(request.args.get('q', '')))
    except ValueError as error:
        return jsonify(error=str(error)), 400


@cocktails_bp.get('/photo')
@login_required
@role_required('dev', configurable=False)
def photo():
    try:
        return jsonify(image_url=recipe_photo(request.args.get('recipe_id', '')))
    except ValueError as error:
        return jsonify(error=str(error)), 400


@cocktails_bp.post('/download')
@login_required
@role_required('dev', configurable=False)
def download():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Seleziona una ricetta online.'), 400
    try:
        recipe = download_recipe(data.get('provider_id'), data.get('preview_token'))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    logger.info('Ricetta cocktail disponibile in archivio: id=%s', recipe['id'])
    return jsonify(recipe=recipe)


@cocktails_bp.get('')
@login_required
@role_required('dev', configurable=False)
def index():
    return render_template('functions/cocktails.html', recipes=recipes(), cocktail_defaults=defaults(), cocktail_plans=plans(), price_sources=allowed_prices())


@cocktails_bp.post('/calculate')
@login_required
@role_required('dev', configurable=False)
def calculation():
    try:
        result = calculate(request.get_json(silent=True))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    logger.info('Calcolo cocktail completato: ricetta=%s modalita=%s', result['recipe_id'], result['mode'])
    return jsonify(result)
