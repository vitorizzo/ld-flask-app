"""Label editing and direct printing from the quick price lookup."""
from datetime import datetime

from flask import current_app

from extensions import db
from models import Articoli, ProductLabel, ProductLabelArticle
from tools.product_label_raster import render_label_png
from tools.label_ipp import LabelPrinterError, send_label_png
from tools.product_labels import base_code, classify, clean_label, integer, label_data, logger


class LabelConflict(Exception):
    pass


def _article_template(code):
    link = db.session.get(ProductLabelArticle, code)
    if link:
        template = db.session.get(ProductLabel, link.label_id)
        if template:
            return template
    return ProductLabel.query.filter_by(base_code=base_code(code)).first()


def quick_label_data(code):
    article = Articoli.query.filter_by(cod_art=code).first_or_404()
    template = _article_template(code)
    saved = label_data(template) if template else {key: '' for key in ('riga_1', 'riga_2', 'riga_3', 'riga_4', 'prezzo')}
    # Always propose the selected article's current price 3, even when reusing
    # a family label saved with a different price. Missing is distinct from zero.
    saved['prezzo'] = str(article.prezzo_3) if article.prezzo_3 is not None else ''
    # Keep fields empty for a new label; use article text only to propose the layout.
    classification_text = saved if template else {
        'riga_1': article.descrizione or '',
        'riga_2': article.descrizione_aggiuntiva or '',
        'riga_3': '',
    }
    layout, matches = classify(classification_text)
    return {
        'article': {'code': article.cod_art, 'name': article.descrizione or article.cod_art},
        'label': saved,
        'revision': template.revision if template else 0,
        'has_saved_label': bool(template),
        'layout': layout,
        'matches': matches,
    }


def save_label(code, data):
    article = Articoli.query.filter_by(cod_art=code).with_for_update().first_or_404()
    values = clean_label(data)
    copies = integer(data.get('copies'), maximum=2)
    revision = data.get('revision')
    if isinstance(revision, bool) or not isinstance(revision, int) or revision < 0:
        raise ValueError('Revisione etichetta non valida.')
    layout = data.get('layout')
    if layout not in ('normale', 'catalogo'):
        raise ValueError('Seleziona un modello valido.')
    automatic, matches = classify(values)

    template = ProductLabel.query.filter_by(base_code=base_code(code)).with_for_update().first()
    if (template.revision if template else 0) != revision:
        raise LabelConflict('La scheda etichetta è stata modificata da un altro operatore. Riaprila e riprova.')
    if template is None:
        template = ProductLabel(base_code=base_code(code), **values)
        db.session.add(template)
    else:
        for key, value in values.items():
            setattr(template, key, value)
        template.revision += 1
        template.updated_at = datetime.utcnow()
    db.session.flush()
    link = db.session.get(ProductLabelArticle, code)
    if link is None:
        db.session.add(ProductLabelArticle(article_code=code, label_id=template.id))
    elif link.label_id != template.id:
        link.label_id = template.id
    db.session.commit()
    logger.info('Scheda etichetta salvata article=%s layout=%s copies=%s revision=%s matches=%s',
                article.cod_art, layout, copies, template.revision, len(matches))
    return {'values': values, 'copies': copies, 'layout': layout,
            'revision': template.revision, 'automatic_layout': automatic, 'matches': matches}


def print_label(values, layout, copies, article_code):
    host = current_app.config.get('LABEL_PRINTER_HOST', '192.168.1.125:631')
    queue = current_app.config.get('LABEL_PRINTER_QUEUE', 'print')
    title = ''.join(char for char in str(article_code) if char.isprintable())[:80]
    image = render_label_png(values, layout=layout)
    return send_label_png(image.getvalue(), host, queue, copies, f'LDApp etichetta {title}')
