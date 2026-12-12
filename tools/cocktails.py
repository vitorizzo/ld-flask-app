"""Pure quantity calculations. Decimal arithmetic keeps exact bottle boundaries."""
import json
import re
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from functools import lru_cache
from pathlib import Path

FACTORS = {'ml': ('volume', Decimal(1)), 'cl': ('volume', Decimal(10)),
           'l': ('volume', Decimal(1000)), 'g': ('mass', Decimal(1)),
           'kg': ('mass', Decimal(1000)), 'pz': ('pieces', Decimal(1))}
LIMIT = Decimal('10000000')


@lru_cache(maxsize=1)
def recipes():
    return json.loads((Path(__file__).resolve().parents[1] / 'config/cocktail_recipes.json').read_text(encoding='utf-8'))


def number(value, label, *, positive=False):
    raw = str(value).strip().replace(',', '.')
    if len(raw) > 24 or not re.fullmatch(r'\d+(?:\.\d{1,6})?', raw):
        raise ValueError(f'{label}: inserisci un numero valido (massimo 6 decimali).')
    try:
        result = Decimal(raw)
    except InvalidOperation:
        raise ValueError(f'{label}: numero non valido.') from None
    if not result.is_finite() or result > LIMIT or (positive and result <= 0):
        raise ValueError(f'{label}: valore fuori limite (massimo {LIMIT}).')
    return result


def blank(value):
    return value is None or value == ''


def calculate(data):
    if not isinstance(data, dict):
        raise ValueError('Richiesta non valida.')
    recipe = next((r for r in recipes() if r['id'] == data.get('recipe_id')), None)
    if recipe is None:
        raise ValueError('Seleziona un cocktail valido.')
    mode = data.get('mode')
    if mode not in ('target', 'stock'):
        raise ValueError('Modalità di calcolo non valida.')
    supplied = data.get('ingredients', {})
    if not isinstance(supplied, dict) or set(supplied) - {i['id'] for i in recipe['ingredients']}:
        raise ValueError('Ingredienti non validi per questa ricetta.')
    rows, capacities = [], []
    for item in recipe['ingredients']:
        entry = supplied.get(item['id'], {})
        if not isinstance(entry, dict):
            raise ValueError('Dati ingrediente non validi.')
        dose = item['amount']
        manual = dose is None and not blank(entry.get('dose'))
        if manual:
            dose = number(entry['dose'], item['name'] + ': dose', positive=True)
        dose = Decimal(str(dose)) if dose is not None else None
        stock = None
        if not blank(entry.get('stock')):
            unit = entry.get('unit', item['unit'])
            if unit not in FACTORS or FACTORS[unit][0] != FACTORS[item['unit']][0]:
                raise ValueError(f"{item['name']}: unità incompatibile.")
            stock = number(entry['stock'], item['name']) * FACTORS[unit][1] / FACTORS[item['unit']][1]
            if dose is None:
                raise ValueError(f"{item['name']}: indica prima la dose per cocktail.")
            capacities.append((int((stock / dose).to_integral_value(rounding=ROUND_FLOOR)), item['name']))
        rows.append(dict(id=item['id'], name=item['name'], unit=item['unit'],
                         dose=dose, available=stock, manual_dose=manual))
    if mode == 'target':
        count = number(data.get('count'), 'Numero cocktail', positive=True)
        if count != count.to_integral_value() or count > 100000:
            raise ValueError('Numero cocktail: inserisci un intero da 1 a 100000.')
        count = int(count)
    else:
        if not capacities:
            raise ValueError('Inserisci la disponibilità di almeno un ingrediente dosato.')
        count = min(n for n, _ in capacities)
        if count > 100000:
            raise ValueError('La disponibilità supera 100000 cocktail: riduci le quantità.')
    complete = min((int((r['available'] / r['dose']).to_integral_value(rounding=ROUND_FLOOR))
                    if r['available'] is not None else 0 for r in rows if r['dose'] is not None), default=0)
    for row in rows:
        needed = row['dose'] * count if row['dose'] is not None else None
        available = row['available']
        row.update(needed=needed, missing=max(needed - (available or 0), Decimal(0)) if needed is not None else None,
                   remaining=max(available - needed, Decimal(0)) if available is not None else None)
        for field in ('dose', 'available', 'needed', 'missing', 'remaining'):
            if row[field] is not None:
                row[field] = format(row[field], 'f')
    return dict(recipe_id=recipe['id'], name=recipe['name'], mode=mode, count=count,
                complete_dosed=complete, unquantified=[r['name'] for r in rows if r['dose'] is None],
                limiting=[name for n, name in capacities if n == count] if mode == 'stock' else [], rows=rows)
