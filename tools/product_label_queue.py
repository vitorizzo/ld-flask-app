"""Durable label queue: submit once, remove only on confirmed IPP completion."""
import re
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import or_

from extensions import db
from models import LabelPrintItem, User
from tools.label_ipp import LabelPrinterError, get_label_job
from tools.product_labels import label_data, logger


def start_print(row):
    from tools.quick_price_labels import print_label
    if row.status not in ('queued', 'error') or (row.job_id and row.printer_state not in (7, 8, 9)):
        raise ValueError('Stampa gia\u2019 inviata: attendi la verifica dello stato.')
    values, layout, copies, code = label_data(row), row.layout, row.copies, row.article_code
    row.status, row.error, row.job_id, row.printer_state = 'printing', None, None, None
    row.printer_host = current_app.config.get('LABEL_PRINTER_HOST', '192.168.1.125:631')
    row.printer_queue = current_app.config.get('LABEL_PRINTER_QUEUE', 'print')
    row.submitted_at = datetime.utcnow()
    row.revision += 1
    db.session.commit()
    logger.info('Invio coda etichette user=%s item=%s copies=%s', row.user_id, row.id, copies)
    try:
        job = print_label(values, layout, copies, code)
        match = re.fullmatch(r'IPP job (\d+)', job)
        if not match:
            raise LabelPrinterError('Lavoro accettato senza identificativo verificabile. Controlla la stampante prima di riprovare.')
        row.job_id = int(match[1])
    except (LabelPrinterError, OSError) as exc:
        row.status, row.error = 'error', str(exc)
        logger.error('Errore coda etichette user=%s item=%s error=%s', row.user_id, row.id, exc)
        db.session.commit()
        return dict(ok=False, error=row.error, revision=row.revision, queued=True)
    db.session.commit()
    return dict(ok=True, job=job, revision=row.revision, copies=copies)


def process_queue(user_id):
    """Called sequentially by the visible queue; never retry failed Print-Jobs."""
    rows = LabelPrintItem.query.filter_by(user_id=user_id).filter(
        or_(LabelPrintItem.job_id.isnot(None), LabelPrintItem.status == 'printing')
    ).order_by(LabelPrintItem.id).with_for_update().all()
    completed = 0
    for row in rows:
        if row.job_id is None:
            if row.submitted_at and row.submitted_at < datetime.utcnow() - timedelta(seconds=90):
                row.status = 'error'
                row.error = 'Esito non verificato dopo invio interrotto. Controlla la stampante prima di riprovare.'
            continue
        # Terminal errors stay visible until the user explicitly retries/removes.
        if row.status == 'error' and row.printer_state in (7, 8, 9):
            continue
        try:
            job = get_label_job(row.printer_host, row.printer_queue, row.job_id)
            row.printer_state = job['job-state']
            reasons = job.get('job-state-reasons', [])
            if row.printer_state == 9 and 'job-completed-with-errors' not in reasons:
                logger.info('Coda etichette completata user=%s item=%s job=%s', user_id, row.id, row.job_id)
                db.session.delete(row)
                completed += 1
            elif row.printer_state in (7, 8, 9):
                row.status = 'error'
                row.error = job.get('job-state-message') or 'Stampa annullata o terminata con errori.'
            elif row.printer_state in (3, 4, 5, 6):
                row.status = 'queued' if row.printer_state in (3, 4) else 'printing'
                row.error = None
            else:
                raise LabelPrinterError('Stato del lavoro non riconosciuto: controlla la stampante.')
        except LabelPrinterError as exc:
            row.status, row.error = 'error', str(exc)
    db.session.commit()
    # Keep one active job per user's queue. Claim the next row under lock;
    # other open tabs will see the claimed status and cannot submit it again.
    db.session.query(User.id).filter(User.id == user_id).with_for_update().first()
    active = LabelPrintItem.query.filter_by(user_id=user_id).filter(or_(
        LabelPrintItem.status == 'printing',
        LabelPrintItem.job_id.isnot(None) & or_(LabelPrintItem.printer_state.is_(None),
                                               LabelPrintItem.printer_state.in_([3, 4, 5, 6])),
    )).first()
    if not active:
        row = LabelPrintItem.query.filter_by(user_id=user_id, status='queued', job_id=None).order_by(
            LabelPrintItem.id).with_for_update().first()
        if row:
            start_print(row)
    db.session.commit()
    return completed
