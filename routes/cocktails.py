"""Developer draft, with the same live named-role guard on page and API."""
from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required
from tools.role_required import role_required
from tools.cocktails import calculate, recipes
from tools.log_utils import get_logger

cocktails_bp = Blueprint('cocktails', __name__)
logger = get_logger('cocktails')


@cocktails_bp.after_request
def no_store(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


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
