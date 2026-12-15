"""Developer draft, with the same live named-role guard on page and API."""
from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required
from tools.role_required import role_required
from tools.cocktails import calculate, recipes
from tools.log_utils import get_logger
from tools.cocktail_catalog import CatalogError, search_online, download_recipe, recipe_photo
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
        recipe = download_recipe(data.get('provider_id'))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    logger.info('Ricetta cocktail disponibile in archivio: id=%s', recipe['id'])
    return jsonify(recipe=recipe)


@cocktails_bp.get('')
@login_required
@role_required('dev', configurable=False)
def index():
    return render_template('functions/cocktails.html', recipes=recipes())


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
