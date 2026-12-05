"""Label editing and direct printing from the quick price lookup."""
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from flask import current_app

from extensions import db
from models import Articoli, ProductLabel, ProductLabelArticle
from tools.product_label_raster import render_label_png
from tools.product_labels import base_code, classify, clean_label, integer, label_data, logger


class LabelConflict(Exception):
    pass


class LabelPrinterError(Exception):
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
    executable = shutil.which('lp')
    if not executable:
        raise LabelPrinterError('Comando di stampa lp non disponibile sul server.')
    host = current_app.config.get('LABEL_PRINTER_HOST', '192.168.1.125:631')
    queue = current_app.config.get('LABEL_PRINTER_QUEUE', 'print')
    if not host or not queue:
        raise LabelPrinterError('Stampante etichette non configurata sul server.')
    image = render_label_png(values, layout=layout)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix='ldapp-label-', suffix='.png', delete=False) as handle:
            handle.write(image.getvalue())
            temp_path = Path(handle.name)
        title = ''.join(char for char in str(article_code) if char.isprintable())[:80]
        command = [executable, '-h', str(host), '-d', str(queue),
                   '-o', 'media=Custom.1x2.76in', '-o', 'orientation-requested=3',
                   '-o', 'print-scaling=none', '-o', 'print-color-mode=color',
                   '-o', 'printer-resolution=320dpi', '-n', str(copies),
                   '-t', f'LDApp etichetta {title}', str(temp_path)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=20, check=False)
        if result.returncode:
            detail = (result.stderr or result.stdout or 'Errore CUPS senza dettagli.').strip()[:400]
            raise LabelPrinterError(detail)
        return (result.stdout or '').strip()[:240]
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LabelPrinterError(str(exc)[:400]) from exc
    finally:
        if temp_path:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError as exc:
                logger.warning('Rimozione PNG temporaneo etichetta fallita: %s', exc)
