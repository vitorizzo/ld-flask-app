"""TheCocktailDB adapter and shared persistent recipe archive."""
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from datetime import datetime, timezone
import requests
from flask import current_app
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import AppPreference
from tools.cocktails import recipes
from itsdangerous import URLSafeTimedSerializer, BadSignature

PREFIX = 'cocktails.recipe.'


def preview_recipe(provider_id):
    if not isinstance(provider_id,str) or not re.fullmatch(r'\d{1,12}',provider_id):
        raise ValueError('Seleziona un risultato online valido.')
    drinks=remote('lookup',{'i':provider_id})
    if not drinks:
        raise ValueError('Ricetta non più disponibile.')
    recipe=normalize(drinks[0])
    if recipe['provider_id']!=provider_id:
        raise CatalogError('Risposta non coerente con la ricetta selezionata.')
    token=URLSafeTimedSerializer(current_app.secret_key,salt='cocktail-preview-v1').dumps(recipe)
    return dict(recipe=recipe,preview_token=token)


def read_preview(token):
    if not isinstance(token,str) or len(token)>100000:
        raise ValueError('Anteprima non valida.')
    try:
        return URLSafeTimedSerializer(current_app.secret_key,salt='cocktail-preview-v1').loads(token,max_age=3600)
    except BadSignature:
        raise ValueError('Anteprima scaduta o non valida. Riapri la ricetta online.') from None


def image_url(value):
    """Accept only the provider's public cocktail thumbnails."""
    if not isinstance(value, str):
        return None
    if not re.fullmatch(r'https://www\.thecocktaildb\.com/images/media/drink/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png)(?:/(?:small|medium|large))?', value):
        return None
    return value


def recipe_photo(recipe_id):
    recipe = next((r for r in recipes() if r['id'] == recipe_id), None)
    if recipe is None:
        raise ValueError('Cocktail non trovato in archivio.')
    saved = image_url(recipe.get('image_url'))
    if saved:
        return saved
    provider_id = recipe.get('provider_id')
    if provider_id and re.fullmatch(r'\d{1,12}', str(provider_id)):
        drinks = remote('lookup', {'i':str(provider_id)})
        match = next((d for d in drinks if isinstance(d, dict) and str(d.get('idDrink')) == str(provider_id)), None)
    else:
        drinks = remote('search', {'s':recipe['name']})
        names = {recipe['name'].strip().casefold()}
        if recipe_id == 'spritz':
            names.add('aperol spritz')
        match = next((d for d in drinks if isinstance(d, dict) and str(d.get('strDrink') or '').strip().casefold() in names), None)
    return image_url(match.get('strDrinkThumb')) if match else None


class CatalogError(Exception):
    pass


def remote(endpoint, params):
    key = str(current_app.config.get('COCKTAILDB_API_KEY') or '1').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', key):
        raise CatalogError('Chiave CocktailDB non valida: controlla le preferenze applicative.')
    try:
        with requests.get(f'https://www.thecocktaildb.com/api/json/v1/{key}/{endpoint}.php',
                          params=params, timeout=(3, 10), allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                raise CatalogError('Banca dati cocktail non disponibile. Riprova tra poco.')
            content = bytearray()
            for chunk in response.iter_content(16384):
                content.extend(chunk)
                if len(content) > 1024 * 1024:
                    raise CatalogError('La banca dati ha restituito una risposta troppo grande.')
            payload = json.loads(content)
    except (requests.RequestException, ValueError):
        raise CatalogError('Impossibile leggere la banca dati cocktail. Riprova tra poco.') from None
    if not isinstance(payload, dict) or 'drinks' not in payload or (payload.get('drinks') is not None and not isinstance(payload['drinks'], list)):
        raise CatalogError('Risposta della banca dati cocktail non valida.')
    return payload.get('drinks') or []


def measure(raw):
    """Only exact numeric measures. Keep unknown source text for human review."""
    text = raw.strip().lower().replace(',', '.')
    for symbol, fraction in {'¼':'1/4', '½':'1/2', '¾':'3/4', '⅓':'1/3', '⅔':'2/3', '⅛':'1/8'}.items():
        text = text.replace(symbol, ' ' + fraction)
    match = re.fullmatch(r'\s*(\d+(?:\.\d+)?(?:\s+\d+/\d+)?|\d+/\d+)\s*(ml|cl|l|g|kg|oz|fl\.?\s*oz\.?|tsp\.?|tbsp\.?|pieces?|pcs?|leaves?|slices?)\s*', text)
    if not match:
        return None, 'ml'
    try:
        amount = sum((Fraction(part) for part in match[1].split()), Fraction())
        value = Decimal(amount.numerator) / Decimal(amount.denominator)
    except (ValueError, ZeroDivisionError):
        return None, 'ml'
    unit = match[2].replace('.', '')
    factors = {'ml':(1,'ml'), 'cl':(10,'ml'), 'l':(1000,'ml'), 'g':(1,'g'), 'kg':(1000,'g'),
               'oz':(Decimal('29.5735295625'),'ml'), 'floz':(Decimal('29.5735295625'),'ml'),
               'tsp':(5,'ml'), 'tbsp':(15,'ml')}
    factor, unit = factors.get(unit.replace(' ', ''), (1, 'pz'))
    value *= factor
    if value <= 0 or value > 10000000:
        return None, 'ml'
    value = value.quantize(Decimal('.000001'), rounding=ROUND_HALF_UP)
    if value == 0:
        return None, 'ml'
    return format(value.normalize(), 'f'), unit


def normalize(drink):
    if not isinstance(drink, dict) or not re.fullmatch(r'\d{1,12}', str(drink.get('idDrink', ''))):
        raise CatalogError('La ricetta online non ha un identificativo valido.')
    name = str(drink.get('strDrink') or '').strip()[:160]
    if not name:
        raise CatalogError('La ricetta online non ha un nome.')
    ingredients = []
    for index in range(1,16):
        ingredient = str(drink.get(f'strIngredient{index}') or '').strip()[:200]
        if not ingredient:
            continue
        raw = str(drink.get(f'strMeasure{index}') or '').strip()[:150]
        amount, unit = measure(raw)
        ingredients.append(dict(id=f'i{index}', name=ingredient, amount=amount, unit=unit, source_measure=raw))
    if not ingredients:
        raise CatalogError('La ricetta online non contiene ingredienti utilizzabili.')
    provider_id = str(drink['idDrink'])
    italian = str(drink.get('strInstructionsIT') or '').strip()
    method = italian or str(drink.get('strInstructions') or '').strip()
    return dict(id='tcdb-' + provider_id, provider_id=provider_id, name=name,
                image_url=image_url(drink.get('strDrinkThumb')),
                source=f'https://www.thecocktaildb.com/drink/{provider_id}', source_label='TheCocktailDB',
                method=method[:12000] or 'Preparazione non disponibile nella fonte.',
                language='it' if italian else 'en', ingredients=ingredients,
                notes='Misure convertite: oz = oncia fluida USA (29,5735295625 ml); tsp = 5 ml; tbsp = 15 ml. Dosi non riconosciute da verificare manualmente. Ghiaccio e guarnizioni nelle istruzioni vanno considerati anche se assenti dall’elenco.',
                imported_at=datetime.now(timezone.utc).isoformat())


def search_online(query):
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 80:
        raise ValueError('Inserisci un nome da 2 a 80 caratteri.')
    drinks = remote('search', {'s':query.strip()})
    found = []
    for drink in drinks[:30]:
        try:
            recipe = normalize(drink)
        except CatalogError:
            continue
        found.append(dict(provider_id=recipe['provider_id'], name=recipe['name']))
    return found


def download_recipe(provider_id, preview_token=None):
    if not isinstance(provider_id, str) or not re.fullmatch(r'\d{1,12}', provider_id):
        raise ValueError('Seleziona un risultato online valido.')
    key = PREFIX + provider_id
    saved = AppPreference.query.filter_by(key=key).first()
    if saved:
        return saved.value_json
    if preview_token:
        recipe = read_preview(preview_token)
    else:
        drinks = remote('lookup', {'i':provider_id})
        if not drinks:
            raise ValueError('La ricetta selezionata non è più disponibile.')
        recipe = normalize(drinks[0])
    if recipe['provider_id'] != provider_id:
        raise CatalogError('La banca dati ha restituito una ricetta diversa da quella selezionata.')
    existing = next((r for r in recipes() if r['name'].strip().casefold() == recipe['name'].casefold()), None)
    if existing and not preview_token:
        return existing
    db.session.add(AppPreference(key=key, category='Ricettario cocktail', label=recipe['name'],
                                 value_type='json', value_json=recipe))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        saved = AppPreference.query.filter_by(key=key).first()
        if saved is None:
            raise
        return saved.value_json
    return recipe
