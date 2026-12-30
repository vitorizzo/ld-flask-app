"""One state transition and one accounting case per PayByLink, for callbacks and polling."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy.orm import selectinload

from extensions import db
from models import AdministrationPaymentLink, BusinessRegistry, CustomerPaymentCase, CustomerPaymentEvent
from tools.log_utils import get_logger
from tools.nexi_xpay import NexiXPayClassic, NexiXPayClient, NexiXPayError, _normalize_environment

logger = get_logger("administration_payment_links")
STATUS_LABELS = {"creating": "Creazione", "active": "Da pagare", "provider_uncertain": "Da verificare",
                 "paid": "Pagato", "failed": "Non riuscito", "cancelled": "Annullato", "expired": "Scaduto"}
ACCOUNTING_LABELS = {"awaiting_accounting": "Da contabilizzare", "under_review": "In verifica",
                     "partially_accounted": "Parzialmente contabilizzato", "accounted": "Contabilizzato",
                     "rejected": "Rigettato", "cancelled": "Annullato"}


def customer_links(registry_id):
    if registry_id is None:
        return []
    return (AdministrationPaymentLink.query.options(selectinload(AdministrationPaymentLink.payment_case))
            .filter_by(registry_id=registry_id)
            .order_by(AdministrationPaymentLink.created_at.desc(), AdministrationPaymentLink.id.desc()).limit(100).all())


def associate_customer(link, registry_id):
    try:
        if isinstance(registry_id, bool):
            raise ValueError()
        registry_id = int(registry_id)
    except (ValueError, TypeError):
        raise ValueError("Seleziona un cliente dall'anagrafica.")
    registry = db.session.query(BusinessRegistry.id).filter_by(id=registry_id, kind="customer", is_active=True).first()
    if registry is None:
        raise ValueError("Il cliente selezionato non è disponibile.")
    if link.registry_id is not None and link.registry_id != registry.id:
        raise ValueError("Il link è già associato a un altro cliente.")
    link.registry_id = registry.id
    if link.payment_case is not None:
        if link.payment_case.registry_id not in (None, registry.id):
            raise ValueError("La pratica è già associata a un altro cliente.")
        link.payment_case.registry_id = registry.id
    logger.info("Associazione link=%s cliente=%s", link.id, registry.id)


def apply_status(link, status, *, source, operation_id=None, event_id=None):
    """Caller holds the link row lock; commit link and case in the same transaction."""
    now = datetime.now(timezone.utc)
    previous = link.status
    # A failed retry or an old callback cannot undo a confirmed payment.
    if previous != "paid" or status == "paid":
        link.status = status
    link.status_checked_at = now
    link.status_check_error = None
    if operation_id:
        link.provider_operation_id = str(operation_id)[:160]
    if event_id:
        link.provider_last_event_id = str(event_id)[:80]
    if link.status == "paid":
        link.provider_confirmed_at = link.provider_confirmed_at or now
        if link.payment_case_id is None:
            case = CustomerPaymentCase(
                registry_id=link.registry_id, created_by_user_id=link.created_by_user_id,
                case_type="payment_link", status="awaiting_accounting", currency=link.currency,
                declared_amount=link.amount, payment_reference=link.provider_order_id,
                note=link.description, provider=link.provider,
                provider_reference=link.provider_reference, provider_operation_id=link.provider_operation_id,
                submitted_at=now, provider_confirmed_at=link.provider_confirmed_at,
            )
            db.session.add(case)
            db.session.flush()
            link.payment_case_id = case.id
            db.session.add(CustomerPaymentEvent(
                case_id=case.id, event_type="payment_link_confirmed", to_status="awaiting_accounting",
                message="Pagamento tramite link confermato da Nexi; da registrare in contabilità.",
                event_metadata={"payment_link_id": link.id, "source": source},
            ))
            logger.info("Pratica contabile creata link=%s pratica=%s cliente=%s", link.id, case.id, link.registry_id)
    if previous != link.status:
        logger.info("Stato link=%s %s -> %s fonte=%s", link.id, previous, link.status, source)


def _validate_amount(link, amount, currency):
    try:
        actual = Decimal(str(amount))
        expected = Decimal(link.amount) * 100
        if not actual.is_finite() or actual != expected or str(currency).upper() != link.currency:
            raise ValueError()
    except (ValueError, TypeError, ArithmeticError):
        raise NexiXPayError("Importo o valuta Nexi non corrispondenti al link.")


def apply_classic_report(link, row):
    if str(row.get("codiceTransazione") or "") != link.provider_order_id:
        raise NexiXPayError("Il riferimento Nexi non corrisponde al link.")
    _validate_amount(link, row.get("importo"), row.get("divisa"))
    # Match the documented description as well as the numeric outcome.
    statuses = {"Link P@ymail non utilizzato": "active", "Pagamento Effettuato Correttamente": "paid",
                "Pagamento Non Riuscito": "failed"}
    status = statuses.get(str(row.get("statoEsteso") or "").strip())
    if status is None or str(row.get("stato")) not in {"0", "1", "2"}:
        raise NexiXPayError("Stato del report Nexi non riconosciuto.")
    if status == "active" and link.expires_at and _utc(link.expires_at) <= datetime.now(timezone.utc):
        status = "expired"
    apply_status(link, status, source="paymail_report")


def apply_v2_operation(link, operation, *, source, event_id=None):
    if str(operation.get("orderId") or "") != link.provider_order_id:
        raise NexiXPayError("Il riferimento Nexi non corrisponde al link.")
    _validate_amount(link, operation.get("operationAmount"), operation.get("operationCurrency"))
    if str(operation.get("channelDetail") or "").upper() not in {"PAY_BY_LINK", "POST_PAYMENT_OPERATION"}:
        raise NexiXPayError("Canale Nexi non valido.")
    result = str(operation.get("operationResult") or "").upper()
    kind = str(operation.get("operationType") or "").upper()
    status = None
    if result == "EXECUTED" and kind == "CAPTURE":
        status = "paid"
    elif result in {"DECLINED", "DENIED_BY_RISK", "THREEDS_FAILED", "FAILED"} and kind in {"AUTHORIZATION", "CAPTURE"}:
        status = "failed"
    elif result == "CANCELED" and kind in {"AUTHORIZATION", "CAPTURE"}:
        status = "cancelled"
    if status:
        apply_status(link, status, source=source, operation_id=operation.get("operationId"), event_id=event_id)


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def sync_payment_links():
    """Network only in Celery; one report per creation day, bounded work per run."""
    logger.info("Avvio verifica stati link Nexi")
    environment = _normalize_environment(current_app.config.get("NEXI_XPAY_ENVIRONMENT"))
    # Expired/failed links remain eligible: a late successful payment still matters.
    links = (AdministrationPaymentLink.query.filter(
        AdministrationPaymentLink.status != "paid",
        AdministrationPaymentLink.created_at >= datetime.now(timezone.utc) - timedelta(days=90),
    ).order_by(AdministrationPaymentLink.status_checked_at.asc().nullsfirst(), AdministrationPaymentLink.id).limit(100).all())
    snapshots = [(item.id, item.provider, item.provider_order_id, _utc(item.created_at).astimezone(ZoneInfo("Europe/Rome")).date(),
                  item.provider_environment) for item in links]
    db.session.rollback()  # No DB transaction while waiting for the remote provider.
    reports = {}
    errors = 0
    for link_id, provider, order_id, creation_day, link_environment in snapshots:
        try:
            if link_environment and link_environment != environment:
                raise NexiXPayError("Ambiente Nexi diverso da quello di emissione; verifica sospesa.")
            if provider == "nexi_xpay_classic":
                if creation_day not in reports:
                    try:
                        reports[creation_day] = NexiXPayClassic.from_app().report_paymail(creation_day, creation_day)
                    except NexiXPayError as exc:
                        reports[creation_day] = exc
                report = reports[creation_day]
                if isinstance(report, Exception):
                    raise report
                matches = [r for r in report if str(r.get("codiceTransazione") or "") == order_id]
                if len(matches) != 1:
                    raise NexiXPayError("Link non trovato univocamente nel report Nexi; esito da verificare.")
                outcome = matches[0]
            else:
                payload = NexiXPayClient.from_app().get_order(order_id)
                order_status = payload.get("orderStatus") or {}
                operations = order_status.get("operations")
                if not isinstance(operations, list):
                    raise NexiXPayError("Nexi non ha restituito le operazioni dell'ordine.")
                outcome = operations
            link = db.session.execute(db.select(AdministrationPaymentLink).filter_by(id=link_id).with_for_update()).scalar_one()
            if provider == "nexi_xpay_classic":
                apply_classic_report(link, outcome)
            else:
                # Evaluate captures first; subsequent failed attempts never undo success.
                for operation in outcome:
                    apply_v2_operation(link, operation, source="order_report")
                link.status_checked_at = datetime.now(timezone.utc)
                link.status_check_error = None
            link.provider_environment = link.provider_environment or environment
            db.session.commit()
        except NexiXPayError as exc:
            db.session.rollback()
            link = db.session.get(AdministrationPaymentLink, link_id)
            link.status_checked_at = datetime.now(timezone.utc)
            link.status_check_error = str(exc)[:255]
            db.session.commit()
            errors += 1
            logger.warning("Verifica link=%s non conclusa: %s", link_id, exc)
        except Exception:
            db.session.rollback()
            errors += 1
            logger.exception("Errore verifica link=%s", link_id)
    # Recovery for old confirmed links and durable in-app notification if a callback was missed.
    for link_id, in db.session.query(AdministrationPaymentLink.id).filter(
        AdministrationPaymentLink.status == "paid", AdministrationPaymentLink.payment_case_id.is_(None),
    ).limit(100).all():
        link = db.session.execute(db.select(AdministrationPaymentLink).filter_by(id=link_id).with_for_update()).scalar_one()
        apply_status(link, "paid", source="confirmed_link_recovery")
        db.session.commit()
    logger.info("Verifica link conclusa controllati=%s errori=%s", len(snapshots), errors)
    return {"success": errors == 0, "checked": len(snapshots), "errors": errors}
