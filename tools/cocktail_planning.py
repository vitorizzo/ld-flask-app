"""Shared defaults, recipe plans and explicit package costing for cocktails."""
import copy
import re
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP, localcontext
from flask import has_app_context
from flask_login import current_user
from sqlalchemy import or_
from models import AppPreference, Articoli
from extensions import db
from tools.cocktails import number, blank, FACTORS, recipes, local_recipes
from tools.product_pricing import selectable_price_lists, product_price_value
from tools.article_barcodes import barcode_family_filter

DEFAULTS = dict(revision=0, add_ice=False, rules=[
    dict(names='ghiaccio, ice, ghiaccio per shaker, ice cubes', amount='', unit='g'),
    dict(names='soda, soda water, soda (uno spruzzo)', amount='', unit='ml')])


class PlanConflict(ValueError):
    pass


def stored(key, default):
    if not has_app_context():
        return copy.deepcopy(default)
    row = AppPreference.query.filter_by(key=key).first()
    return copy.deepcopy(row.value_json if row else default)


def defaults():
    return stored('cocktails.defaults', DEFAULTS)


def write_document(key, label, value, revision):
    from sqlalchemy.exc import IntegrityError
    row = AppPreference.query.filter_by(key=key).with_for_update().first()
    actual = (row.value_json or {}).get('revision', 0) if row else 0
    if isinstance(revision, bool) or not isinstance(revision, int) or revision != actual:
        raise PlanConflict('Dati modificati in un’altra sessione. Ricarica la pagina e riprova.')
    value = dict(value, revision=actual + 1)
    if row:
        row.value_json = value
    else:
        db.session.add(AppPreference(key=key, category='Cocktail', label=label[:160], value_type='json', value_json=value))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise PlanConflict('Configurazione appena creata da un’altra sessione. Ricarica.') from None
    return value


def save_defaults(data):
    if not isinstance(data, dict) or not isinstance(data.get('rules'), list) or len(data['rules']) > 30 or not isinstance(data.get('add_ice'), bool):
        raise ValueError('Impostazioni non valide (massimo 30 regole).')
    rules, seen = [], set()
    for row in data['rules']:
        if not isinstance(row, dict):
            raise ValueError('Regola non valida.')
        names = str(row.get('names') or '').strip()
        if not names or len(names) > 400 or row.get('unit') not in ('ml', 'g', 'pz'):
            raise ValueError('Ogni regola richiede nomi e unità ml, g o pezzi.')
        aliases={canonical(alias) for alias in names.split(',')}
        if '' in aliases:
            raise ValueError('Nome ingrediente vuoto.')
        if seen.intersection(aliases):
            raise ValueError('Uno stesso ingrediente compare in più regole.')
        seen.update(aliases)
        amount = '' if blank(row.get('amount')) else str(number(row['amount'], 'Dose base', positive=True))
        rules.append(dict(names=names, amount=amount, unit=row['unit']))
    return write_document('cocktails.defaults', 'Valori base cocktail', dict(rules=rules, add_ice=data['add_ice']), data.get('revision'))


def canonical(name):
    return re.sub(r'\s+', ' ', re.sub(r'\([^)]*\)', '', str(name))).strip().casefold()


def apply_defaults(recipe):
    result = copy.deepcopy(recipe)
    settings = defaults()
    for item in result['ingredients']:
        if item['amount'] is None:
            match = next((r for r in settings['rules'] if canonical(item['name']) in {canonical(x) for x in r['names'].split(',')} and r['amount'] != ''), None)
            if match:
                item.update(amount=match['amount'], unit=match['unit'], default_dose=True)
    ice_rule=next((r for r in settings['rules'] if 'ghiaccio' in {canonical(x) for x in r['names'].split(',')} and r['amount'] != ''),None)
    ice_aliases={'ghiaccio','ghiaccio per shaker','ice','ice cubes'} | ({canonical(x) for x in ice_rule['names'].split(',')} if ice_rule else set())
    if settings.get('add_ice') and ice_rule and not any(canonical(i['name']) in ice_aliases for i in result['ingredients']):
        result['ingredients'].append(dict(id='default-ice', name='Ghiaccio', amount=ice_rule['amount'], unit=ice_rule['unit'], default_dose=True))
    return result


def prepared_recipe(data):
    if data.get('preview_token'):
        from tools.cocktail_catalog import read_preview
        recipe = read_preview(data['preview_token'])
        if recipe['id'] != data.get('recipe_id'):
            raise ValueError('Anteprima non coerente con il cocktail selezionato.')
    else:
        recipe = next((r for r in recipes() if r['id'] == data.get('recipe_id')), None)
    return apply_defaults(recipe) if recipe else None


def delete_recipe(recipe_id):
    recipe = next((r for r in recipes() if r['id'] == recipe_id), None)
    if not recipe:
        raise ValueError('Ricetta non presente in archivio.')
    if recipe_id in {r['id'] for r in local_recipes()}:
        key = 'cocktails.hidden.' + recipe_id
        if not AppPreference.query.filter_by(key=key).first():
            db.session.add(AppPreference(key=key,category='Cocktail',label='Ricetta esclusa: '+recipe['name'],value_type='json',value_json={'hidden':True}))
    else:
        AppPreference.query.filter_by(key='cocktails.recipe.' + recipe['provider_id']).delete(synchronize_session=False)
    AppPreference.query.filter_by(key='cocktails.plan.' + recipe_id).delete(synchronize_session=False)
    db.session.commit()


def plans():
    return {r.key[len('cocktails.plan.'):]:r.value_json for r in AppPreference.query.filter(AppPreference.key.startswith('cocktails.plan.')).all()}


def save_plan(data):
    if not isinstance(data, dict):
        raise ValueError('Abbinamenti non validi.')
    recipe = prepared_recipe(data)
    if not recipe or data.get('preview_token'):
        raise ValueError('Salva prima la ricetta nel ricettario.')
    entries = data.get('ingredients')
    if not isinstance(entries, dict) or set(entries) - {i['id'] for i in recipe['ingredients']}:
        raise ValueError('Ingredienti non validi.')
    articles, permitted = product_context(entries)
    clean = {}
    for item in recipe['ingredients']:
        entry = entries.get(item['id'], {})
        if not isinstance(entry, dict):
            raise ValueError('Dati ingrediente non validi.')
        dose = entry.get('dose')
        if not blank(dose):
            dose = str(number(dose, 'Dose', positive=True))
        unit = entry.get('dose_unit') or item['unit']
        if unit not in ('ml','g','pz'):
            raise ValueError('Unità dose non valida.')
        if dose and item['amount'] is not None and Decimal(dose)==Decimal(str(item['amount'])) and unit==item['unit']:
            dose=''  # An unchanged base dose should follow future shared defaults.
        products = validate_products(entry.get('products', []), unit, articles=articles, permitted=permitted)
        clean[item['id']] = dict(dose=dose or '', dose_unit=unit, products=products)
    return write_document('cocktails.plan.'+recipe['id'], 'Abbinamenti '+recipe['name'],
                          dict(ingredients=clean), data.get('revision'))


def allowed_prices():
    return dict(selectable_price_lists(current_user))


def products_search(query, page=1, basis='costo'):
    if basis not in allowed_prices():
        raise ValueError('Fonte prezzo non autorizzata.')
    query = query.strip()
    if not 2 <= len(query) <= 160:
        return dict(products=[], has_more=False)
    pattern = '%' + query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_') + '%'
    family, is_barcode = barcode_family_filter(query)
    condition = family if is_barcode else or_(Articoli.cod_art.ilike(pattern,escape='\\'),Articoli.descrizione.ilike(pattern,escape='\\'),Articoli.descrizione_aggiuntiva.ilike(pattern,escape='\\'))
    rows = Articoli.query.filter(condition).order_by(Articoli.descrizione,Articoli.cod_art).offset((page-1)*20).limit(21).all()
    return dict(products=[dict(code=a.cod_art, name=a.descrizione or a.cod_art, detail=a.descrizione_aggiuntiva or '',
                               price=None if product_price_value(a,basis) is None else str(product_price_value(a,basis))) for a in rows[:20]], has_more=len(rows)>20)


def product_context(entries):
    if any(isinstance(entry,dict) and isinstance(entry.get('products'),list) and len(entry['products'])>10 for entry in entries.values()):
        raise ValueError('Massimo 10 prodotti per ingrediente.')
    codes={p['code'] for entry in entries.values() if isinstance(entry,dict) and isinstance(entry.get('products'),list)
           for p in entry['products'] if isinstance(p,dict) and isinstance(p.get('code'),str) and 1<=len(p['code'])<=255}
    if not codes:
        return {}, {}
    return {a.cod_art:a for a in Articoli.query.filter(Articoli.cod_art.in_(codes)).all()}, allowed_prices()


def validate_products(products, unit, *, articles=None, permitted=None):
    if not isinstance(products,list) or len(products)>10:
        raise ValueError('Massimo 10 prodotti per ingrediente.')
    result=[]
    for item in products:
        if not isinstance(item,dict) or not isinstance(item.get('code'),str) or not 1<=len(item['code'])<=255:
            raise ValueError('Seleziona un prodotto dall’elenco.')
        article=db.session.get(Articoli,item['code']) if articles is None else articles.get(item['code'])
        if article is None:
            raise ValueError('Prodotto non più presente: '+item['code'])
        share=number(item.get('share'), 'Percentuale del prodotto', positive=True)
        if share>100:
            raise ValueError('La percentuale non può superare 100.')
        package_unit=item.get('package_unit',unit)
        if not isinstance(package_unit,str) or package_unit not in FACTORS or FACTORS[package_unit][0]!=FACTORS[unit][0]:
            raise ValueError('Formato confezione incompatibile con la dose di '+article.cod_art)
        package=None if blank(item.get('package_amount')) else number(item['package_amount'],'Contenuto confezione',positive=True)
        # A missing format is permitted but produces an explicitly incomplete estimate.
        price=None if blank(item.get('manual_price')) else number(item['manual_price'],'Prezzo confezione')
        source=item.get('price_source','costo')
        if not isinstance(source,str) or (source!='manual' and source not in (allowed_prices() if permitted is None else permitted)):
            raise ValueError('Fonte prezzo non autorizzata.')
        result.append(dict(code=article.cod_art,name=article.descrizione or article.cod_art,share=str(share),package_amount=str(package) if package else '',
                           package_unit=package_unit,price_source=source,manual_price=str(price) if price is not None else ''))
    if result and sum(Decimal(p['share']) for p in result)!=100:
        raise ValueError('Le percentuali dei prodotti di ogni ingrediente devono sommare 100%.')
    return result


def money(value):
    return format(value.quantize(Decimal('.01'),rounding=ROUND_HALF_UP),'f')


def costing(result, supplied):
    with localcontext() as context:
        context.prec=50
        return _costing(result,supplied)


def _costing(result, supplied):
    articles, permitted = product_context(supplied)
    groups={}; unresolved=[]; per_drink=Decimal(0); total=Decimal(0)
    for row in result['rows']:
        selected=supplied.get(row['id'],{}).get('products',[])
        if not selected:
            unresolved.append(row['name']+': prodotto non abbinato')
            row['products']=[]
            continue
        products=validate_products(selected,row['unit'],articles=articles,permitted=permitted)
        row['products']=[]
        for p in products:
            article=articles[p['code']]
            price=Decimal(p['manual_price']) if p['price_source']=='manual' and p['manual_price']!='' else (
                None if p['price_source']=='manual' else product_price_value(article,p['price_source']))
            if price is not None and (not Decimal(str(price)).is_finite() or Decimal(str(price))<0):
                price=None
            row['products'].append(dict(code=article.cod_art,name=article.descrizione or article.cod_art,share=p['share']))
            size=Decimal(p['package_amount'])*FACTORS[p['package_unit']][1]/FACTORS[row['unit']][1] if p['package_amount'] else None
            if row['dose'] is None or size is None or price is None:
                unresolved.append(row['name']+' / '+article.cod_art+': dose, formato o prezzo mancante')
            key=article.cod_art
            signature=(str(size.normalize()) if size is not None else None,FACTORS[row['unit']][0],p['price_source'],str(Decimal(str(price)).normalize()) if price is not None else None)
            if key in groups and groups[key]['signature']!=signature:
                raise ValueError('Lo stesso prodotto ha formati o prezzi incoerenti: '+key)
            if key not in groups:
                groups[key]=dict(code=key,name=article.descrizione or key,unit=row['unit'],package_size=size,
                                 needed=Decimal(0),missing=Decimal(0),price=Decimal(str(price)) if price is not None else None,
                                 signature=signature,price_source=p['price_source'],complete=True)
            g=groups[key]
            if g['unit']!=row['unit']:
                raise ValueError('Stesso prodotto associato a dimensioni incompatibili: '+key)
            if row['dose'] is None:
                g['complete']=False
                continue
            share=Decimal(p['share'])/100
            needed=Decimal(row['needed'])*share; missing=Decimal(row['missing'])*share
            g['needed']+=needed;g['missing']+=missing
            if size is not None and price is not None:
                per_drink+=Decimal(row['dose'])*share/size*Decimal(str(price))
                total+=needed/size*Decimal(str(price))
    shopping=[];spend=Decimal(0)
    for g in groups.values():
        packs=int((g['missing']/g['package_size']).to_integral_value(rounding=ROUND_CEILING)) if g['package_size'] and g['complete'] else None
        expense=Decimal(packs)*g['price'] if packs is not None and g['price'] is not None else None
        if expense is not None:
            spend+=expense
        shopping.append(dict(code=g['code'],name=g['name'],unit=g['unit'],needed=str(g['needed']) if g['complete'] else None,
                             missing=str(g['missing']) if g['complete'] else None,package_amount=str(g['package_size']) if g['package_size'] else None,
                             packages=packs,package_price=money(g['price']) if g['price'] is not None else None,
                             price_source=g['price_source'],purchase_cost=money(expense) if expense is not None else None))
    return dict(shopping=shopping,cost_complete=not unresolved,cost_issues=unresolved,
                consumption_cost=money(total) if not unresolved else None,
                cocktail_cost=money(per_drink) if not unresolved else None,
                purchase_cost=money(spend) if not unresolved else None,
                known_consumption_cost=money(total),known_purchase_cost=money(spend))
