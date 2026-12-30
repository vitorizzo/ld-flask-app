from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parseaddr
import hmac
import os
import base64
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_mail import Message
from flask_login import current_user, login_required
from sqlalchemy import case, func
from sqlalchemy.orm import selectinload

from extensions import db
from models import (
    AdministrationPaymentLink,
    AdministrationPaymentLinkDelivery,
    AppPreference,
    BusinessRegistry,
    BusinessRegistryContact,
    CustomerAccountEntry,
    CustomerAccountStatementImport,
    CustomerAccountingItemState,
    CustomerPaymentCase,
    CustomerPaymentAllocation,
    CustomerPaymentEvent,
    User,
    CashDay,
    CashCheck,
    CashIssuedCheck,
)
from tools.log_utils import get_logger, log_task
from tools.mail_accounts import account_sender, get_email_account, send_account_mail
from tools.nexi_xpay import NexiXPayClassic, NexiXPayClient, NexiXPayError, NexiXPayUncertainError, _normalize_environment
from tools.customer_payments import account_entry_source_key, account_entry_snapshot, is_selectable_settlement_item
from tools.role_required import role_required
from tools.customer_account_rows import open_account_entries
from tools.customer_credit_templates import PREFIX as CREDIT_TEMPLATE_PREFIX, template_rows, template_data, validate_template, new_template
from tools.customer_credit_pdf import communication_pdf
from tools.payment_link_status import (associate_customer, apply_status, apply_v2_operation, customer_links, STATUS_LABELS, ACCOUNTING_LABELS)


administration_bp = Blueprint("administration", __name__)
logger = get_logger("administration")


def _nexi_api_key():
    """Restituisce la API key XPay anche quando il refresh runtime non è ancora avvenuto."""
    configured = str(current_app.config.get("NEXI_XPAY_API_KEY") or "").strip()
    if configured:
        return configured
    try:
        preference = AppPreference.query.filter_by(key="nexi_xpay.api_key").first()
        value = str(preference.python_value() or "").strip() if preference else ""
        # Compatibilità con eventuali righe create prima che il campo fosse marcato
        # come secret: in quel caso il valore storico può essere ancora in value_text.
        if not value and preference is not None:
            value = str(preference.value_text or "").strip()
        if value:
            current_app.config["NEXI_XPAY_API_KEY"] = value
        return value
    except Exception:
        logger.debug("Impossibile leggere la API key Nexi dalle preferenze", exc_info=True)
        return ""


def _nexi_classic_configured():
    values = {
        "NEXI_XPAY_ALIAS": "nexi_xpay.alias",
        "NEXI_XPAY_MAC_KEY": "nexi_xpay.mac_key",
    }
    try:
        for config_key, preference_key in values.items():
            if str(current_app.config.get(config_key) or "").strip():
                continue
            preference = AppPreference.query.filter_by(key=preference_key).first()
            value = str(preference.python_value() or "").strip() if preference else ""
            if not value and preference is not None:
                value = str(preference.value_text or "").strip()
            if value:
                current_app.config[config_key] = value
    except Exception:
        logger.debug("Impossibile leggere le credenziali classiche Nexi dalle preferenze", exc_info=True)
    return bool(
        str(current_app.config.get("NEXI_XPAY_ALIAS") or "").strip()
        and str(current_app.config.get("NEXI_XPAY_MAC_KEY") or "").strip()
    )


def _nexi_paybylink_classic_configured():
    return _nexi_classic_configured()


def _cash_flow_date(value, fallback):
    try:
        return datetime.strptime(str(value or ""), "%Y-%m-%d").date()
    except ValueError:
        return fallback


def _cash_flow_item(day, amount, direction, source, description, reference):
    numeric = float(Decimal(str(amount or 0)))
    signed = numeric if direction == "in" else -numeric
    return {
        "date": day.isoformat(), "amount": round(signed, 2),
        "direction": direction, "source": source,
        "description": description or source, "reference": reference,
    }


def _cash_flow_payload(start_date, end_date, include_entries, include_expenses, customer_filter="", supplier_filter=""):
    days = {}
    cursor = start_date
    while cursor <= end_date:
        days[cursor.isoformat()] = {"date": cursor.isoformat(), "entries": 0.0, "expenses": 0.0, "total": 0.0, "categories": {"entry_cashed": 0.0, "entry_pending": 0.0, "expense_returned": 0.0, "expense_pending": 0.0}, "items": []}
        cursor += timedelta(days=1)

    def add(item):
        bucket = days.get(item["date"])
        if not bucket:
            return
        bucket["items"].append(item)
        if item["direction"] == "in":
            bucket["entries"] = round(bucket["entries"] + item["amount"], 2)
        else:
            bucket["expenses"] = round(bucket["expenses"] + item["amount"], 2)
        bucket["categories"][item["category"]] = round(bucket["categories"][item["category"]] + abs(item["amount"]), 2)
        bucket["total"] = round(bucket["entries"] + bucket["expenses"], 2)

    if include_entries:
        for row in CashCheck.query.all():
            customer = row.customer.display_name if row.customer else None
            if customer_filter and customer_filter.casefold() not in (customer or "").casefold():
                continue
            settled = row.status == "cashed"
            flow_date = (row.updated_at.date() if settled and row.updated_at else None) or row.due_date or row.received_date
            item = _cash_flow_item(flow_date, row.amount, "in", "Assegno cliente incassato" if settled else "Assegno cliente da incassare", customer, f"Assegno cliente #{row.id}")
            item["category"] = "entry_cashed" if settled else "entry_pending"
            add(item)

    if include_expenses:
        for row in CashIssuedCheck.query.join(CashIssuedCheck.expense).join(CashDay).all():
            expense = row.expense
            supplier = expense.supplier or expense.notes or ""
            if supplier_filter and supplier_filter.casefold() not in supplier.casefold():
                continue
            settled = row.status == "rientrato"
            flow_date = (row.registered_at.date() if settled and row.registered_at else None) or row.due_date or expense.cash_day.day_date
            item = _cash_flow_item(flow_date, row.amount, "out", "Assegno emesso rientrato" if settled else "Assegno emesso da pagare", expense.supplier or expense.notes, f"Assegno emesso #{row.id}")
            item["category"] = "expense_returned" if settled else "expense_pending"
            add(item)
    return list(days.values())

UNKNOWN_AREA = "Provincia non definita"
UNKNOWN_ZONE = "Comune non definito"
MONTH_LABELS = (
    "Gen", "Feb", "Mar", "Apr", "Mag", "Giu",
    "Lug", "Ago", "Set", "Ott", "Nov", "Dic",
)
MANUAL_ACCOUNTING_STATUS_LABELS = {
    "awaiting_accounting": "In fase di contabilizzazione",
    "under_review": "In fase di verifica",
}
ACCOUNTING_ITEM_STATUS_LABELS = {
    "creating_checkout": "Preparazione pagamento in corso",
    "checkout_ready": "Pagamento da completare",
    "provider_authorized": "Pagamento autorizzato",
    "provider_uncertain": "Pagamento in verifica tecnica",
    **MANUAL_ACCOUNTING_STATUS_LABELS,
    "partially_accounted": "Parzialmente contabilizzato",
    "accounted": "Contabilizzato",
    "rejected": "Rigettato",
    "cancelled": "Annullato",
    "failed": "Pagamento non riuscito",
    "expired": "Scaduto",
}


@administration_bp.route("/cash-flow", methods=["GET"])
@login_required
@role_required("office")
def cash_flow():
    return render_template("administration/cash_flow.html")


@administration_bp.route("/api/cash-flow", methods=["GET"])
@login_required
@role_required("office")
def cash_flow_api():
    today = date.today()
    default_start = today - timedelta(days=30)
    start_date = _cash_flow_date(request.args.get("from"), default_start)
    end_date = _cash_flow_date(request.args.get("to"), today)
    if end_date < start_date:
        return jsonify({"ok": False, "error": "La data finale deve essere successiva alla data iniziale."}), 400
    if (end_date - start_date).days > 366:
        return jsonify({"ok": False, "error": "L'intervallo massimo consultabile è di 366 giorni."}), 400
    include_entries = request.args.get("entries", "1") != "0"
    include_expenses = request.args.get("expenses", "1") != "0"
    customer_filter = (request.args.get("customer") or "").strip()
    supplier_filter = (request.args.get("supplier") or "").strip()
    return jsonify({
        "ok": True,
        "from": start_date.isoformat(),
        "to": end_date.isoformat(),
        "entries": include_entries,
        "expenses": include_expenses,
        "customer": customer_filter,
        "supplier": supplier_filter,
        "days": _cash_flow_payload(start_date, end_date, include_entries, include_expenses, customer_filter, supplier_filter),
    })


def _base36(value):
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    value = int(value)
    result = "0"
    if value > 0:
        chars = []
        while value:
            value, remainder = divmod(value, 36)
            chars.append(alphabet[remainder])
        result = "".join(reversed(chars))
    return result


def _public_url(endpoint=None, **values):
    if endpoint:
        path = url_for(endpoint, _external=False, **values)
    else:
        path = "/"
    base_url = current_app.config.get("PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL") or "https://ldapp.ldenoteca.it"
    return f"{str(base_url).rstrip('/')}{path}"


def _parse_positive_amount(raw_value):
    normalized = str(raw_value or "").strip().replace(" ", "")
    if "," in normalized:
        normalized = normalized.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(normalized).quantize(Decimal("0.01"))
    except (ArithmeticError, ValueError):
        return None
    return amount if Decimal("0.01") <= amount <= Decimal("999999999999.99") else None


def _valid_email(value):
    value = str(value or "").strip()
    parsed = parseaddr(value)[1]
    return parsed if parsed and parsed == value and "@" in parsed and len(parsed) <= 255 else None


def _latest_statement_import():
    return CustomerAccountStatementImport.query.order_by(
        CustomerAccountStatementImport.imported_at.desc(),
        CustomerAccountStatementImport.id.desc(),
    ).first()


def _customer_credit_rows(import_id):
    balance = func.sum(CustomerAccountEntry.signed_amount)
    return (
        db.session.query(
            CustomerAccountEntry.source_customer_code.label("source_customer_code"),
            func.max(CustomerAccountEntry.customer_name).label("customer_name"),
            func.max(CustomerAccountEntry.registry_id).label("registry_id"),
            func.max(BusinessRegistry.province).label("province"),
            func.max(BusinessRegistry.city).label("city"),
            func.count(CustomerAccountEntry.id).label("movement_count"),
            balance.label("balance"),
        )
        .outerjoin(BusinessRegistry, BusinessRegistry.id == CustomerAccountEntry.registry_id)
        .filter(
            CustomerAccountEntry.import_id == import_id,
            CustomerAccountEntry.is_balance_relevant.is_(True),
        )
        .group_by(CustomerAccountEntry.source_customer_code)
        .having(balance > 0)
        .all()
    )


def _history_area_options(import_id):
    rows = (
        db.session.query(BusinessRegistry.province)
        .join(CustomerAccountEntry, CustomerAccountEntry.registry_id == BusinessRegistry.id)
        .filter(
            CustomerAccountEntry.import_id == import_id,
            CustomerAccountEntry.is_balance_relevant.is_(True),
        )
        .distinct()
        .all()
    )
    return sorted(
        {province or UNKNOWN_AREA for (province,) in rows},
        key=str.casefold,
    )


def _monthly_credit_history(selected_area=None, month_limit=24):
    imports = CustomerAccountStatementImport.query.order_by(
        CustomerAccountStatementImport.imported_at.asc(),
        CustomerAccountStatementImport.id.asc(),
    ).all()
    latest_by_month = {}
    for statement_import in imports:
        key = (statement_import.imported_at.year, statement_import.imported_at.month)
        latest_by_month[key] = statement_import
    selected_imports = list(latest_by_month.values())[-month_limit:]
    if not selected_imports:
        return []

    import_ids = [item.id for item in selected_imports]
    customer_balance = func.sum(CustomerAccountEntry.signed_amount)
    customer_rows = (
        db.session.query(
            CustomerAccountEntry.import_id.label("import_id"),
            CustomerAccountEntry.source_customer_code.label("source_customer_code"),
            func.max(BusinessRegistry.province).label("province"),
            func.max(BusinessRegistry.city).label("city"),
            customer_balance.label("balance"),
        )
        .outerjoin(BusinessRegistry, BusinessRegistry.id == CustomerAccountEntry.registry_id)
        .filter(CustomerAccountEntry.import_id.in_(import_ids))
        .filter(CustomerAccountEntry.is_balance_relevant.is_(True))
        .group_by(CustomerAccountEntry.import_id, CustomerAccountEntry.source_customer_code)
        .having(customer_balance > 0)
        .all()
    )

    totals = defaultdict(lambda: Decimal("0"))
    for row in customer_rows:
        if selected_area:
            area_label = row.province or UNKNOWN_AREA
            if area_label != selected_area:
                continue
        totals[row.import_id] += row.balance

    return [
        {
            "label": f"{MONTH_LABELS[item.imported_at.month - 1]} {item.imported_at.year}",
            "value": totals[item.id],
            "imported_at": item.imported_at,
        }
        for item in selected_imports
    ]


def _monthly_customer_credit_history(source_customer_code, month_limit=24):
    imports = CustomerAccountStatementImport.query.order_by(
        CustomerAccountStatementImport.imported_at.asc(),
        CustomerAccountStatementImport.id.asc(),
    ).all()
    latest_by_month = {}
    for statement_import in imports:
        latest_by_month[(statement_import.imported_at.year, statement_import.imported_at.month)] = statement_import
    selected_imports = list(latest_by_month.values())[-month_limit:]
    if not selected_imports:
        return []

    totals = dict(
        db.session.query(
            CustomerAccountEntry.import_id,
            func.sum(CustomerAccountEntry.signed_amount),
        )
        .filter(
            CustomerAccountEntry.import_id.in_([item.id for item in selected_imports]),
            CustomerAccountEntry.source_customer_code == source_customer_code,
            CustomerAccountEntry.is_balance_relevant.is_(True),
        )
        .group_by(CustomerAccountEntry.import_id)
        .all()
    )
    return [
        {
            "label": f"{MONTH_LABELS[item.imported_at.month - 1]} {item.imported_at.year}",
            "value": max(totals.get(item.id, Decimal("0")), Decimal("0")),
        }
        for item in selected_imports
    ]


def _customer_aging(entries, today=None):
    today = today or date.today()
    buckets = [
        {"label": "0–30 gg", "value": Decimal("0")},
        {"label": "31–60 gg", "value": Decimal("0")},
        {"label": "61–90 gg", "value": Decimal("0")},
        {"label": "91–120 gg", "value": Decimal("0")},
        {"label": "Oltre 120 gg", "value": Decimal("0")},
    ]
    weighted_days = Decimal("0")
    net_total = Decimal("0")
    for entry in entries:
        if not entry.is_balance_relevant:
            continue
        reference_date = entry.document_date or entry.registration_date or entry.due_date or today
        age_days = max(0, (today - reference_date).days)
        bucket_index = 0 if age_days <= 30 else 1 if age_days <= 60 else 2 if age_days <= 90 else 3 if age_days <= 120 else 4
        signed_amount = entry.amount if entry.accounting_side == "D" else -entry.amount
        buckets[bucket_index]["value"] += signed_amount
        net_total += signed_amount
        weighted_days += signed_amount * age_days

    average_days = max(0, int((weighted_days / net_total).quantize(Decimal("1")))) if net_total > 0 else 0
    return {
        "average_days": average_days,
        "outstanding_total": net_total,
        "buckets": buckets,
    }


def _credit_communication_contacts(customer):
    registry = customer.registry
    if not registry:
        return {"email": [], "pec": []}
    contacts = {"email": [], "pec": []}
    for contact in sorted(registry.contacts, key=lambda item: (not item.is_primary, item.id)):
        if contact.contact_type in contacts:
            contacts[contact.contact_type].append({
                "id": contact.id,
                "value": contact.value,
                "label": contact.label or ("Principale" if contact.is_primary else "Altro recapito"),
                "is_primary": bool(contact.is_primary),
            })
    return contacts


def _credit_account_available(code):
    account = get_email_account(code, include_password=False, legacy_fallback=False)
    return bool(account and account.get("is_enabled"))


@administration_bp.route("/customer-credit", methods=["GET"])
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def customer_credit():
    current_import = _latest_statement_import()
    if current_import is None:
        return render_template(
            "administration/customer_credit.html",
            current_import=None,
            chart_items=[],
            level="areas",
            area=None,
            zone=None,
            total_exposure=Decimal("0"),
            customer_count=0,
            back_url=None,
            breadcrumbs=[{"label": "Credito", "url": None}],
        )

    area = (request.args.get("area") or "").strip() or None
    zone = (request.args.get("zone") or "").strip() or None
    if zone and not area:
        abort(404)

    rows = _customer_credit_rows(current_import.id)
    history_area_options = _history_area_options(current_import.id)
    selected_history_area_value = (request.args.get("history_area") or "").strip()
    selected_history_area = (
        selected_history_area_value
        if selected_history_area_value in history_area_options
        else None
    )
    history_points = _monthly_credit_history(selected_history_area)
    history_payload = [
        {"label": item["label"], "value": float(item["value"])}
        for item in history_points
    ]
    total_exposure = sum((row.balance for row in rows), Decimal("0"))
    chart_items = []
    breadcrumbs = [{"label": "Credito", "url": url_for("administration.customer_credit")}]
    back_url = None

    if area is None:
        level = "areas"
        grouped = defaultdict(lambda: {"value": Decimal("0"), "customers": set()})
        for row in rows:
            label = row.province or UNKNOWN_AREA
            grouped[label]["value"] += row.balance
            grouped[label]["customers"].add(row.source_customer_code)
        for label, values in grouped.items():
            chart_items.append({
                "label": label,
                "value": values["value"],
                "customer_count": len(values["customers"]),
                "url": url_for("administration.customer_credit", area=label),
            })
        breadcrumbs.append({"label": "Aree", "url": None})
    elif zone is None:
        level = "zones"
        selected_rows = [row for row in rows if (row.province or UNKNOWN_AREA) == area]
        if not selected_rows:
            abort(404)
        grouped = defaultdict(lambda: {"value": Decimal("0"), "customers": set()})
        for row in selected_rows:
            label = row.city or UNKNOWN_ZONE
            grouped[label]["value"] += row.balance
            grouped[label]["customers"].add(row.source_customer_code)
        for label, values in grouped.items():
            chart_items.append({
                "label": label,
                "value": values["value"],
                "customer_count": len(values["customers"]),
                "url": url_for("administration.customer_credit", area=area, zone=label),
            })
        total_exposure = sum((row.balance for row in selected_rows), Decimal("0"))
        back_url = url_for("administration.customer_credit")
        breadcrumbs.extend([
            {"label": "Aree", "url": back_url},
            {"label": area, "url": None},
        ])
    else:
        level = "customers"
        selected_rows = [
            row for row in rows
            if (row.province or UNKNOWN_AREA) == area and (row.city or UNKNOWN_ZONE) == zone
        ]
        if not selected_rows:
            abort(404)
        for row in selected_rows:
            chart_items.append({
                "label": row.customer_name,
                "subtitle": f"Cod. {row.source_customer_code}",
                "value": row.balance,
                "customer_count": 1,
                "movement_count": row.movement_count,
                "url": url_for(
                    "administration.customer_credit_detail",
                    source_customer_code=row.source_customer_code,
                    area=area,
                    zone=zone,
                ),
            })
        total_exposure = sum((row.balance for row in selected_rows), Decimal("0"))
        back_url = url_for("administration.customer_credit", area=area)
        breadcrumbs.extend([
            {"label": "Aree", "url": url_for("administration.customer_credit")},
            {"label": area, "url": back_url},
            {"label": zone, "url": None},
            {"label": "Clienti", "url": None},
        ])

    chart_items.sort(key=lambda item: item["value"], reverse=True)
    chart_payload = [
        {
            "label": item["label"],
            "value": float(item["value"]),
            "url": item["url"],
        }
        for item in chart_items
    ]
    logger.info(
        "Dashboard credito visualizzata: import_id=%s livello=%s area=%s zona=%s voci=%s",
        current_import.id, level, area, zone, len(chart_items),
    )
    return render_template(
        "administration/customer_credit.html",
        current_import=current_import,
        chart_items=chart_items,
        chart_payload=chart_payload,
        history_points=history_points,
        history_payload=history_payload,
        history_area_options=history_area_options,
        selected_history_area_value=selected_history_area or "",
        selected_history_area=selected_history_area,
        level=level,
        area=area,
        zone=zone,
        total_exposure=total_exposure,
        customer_count=sum(item["customer_count"] for item in chart_items),
        back_url=back_url,
        breadcrumbs=breadcrumbs,
    )


@administration_bp.route("/customer-credit/customers", methods=["GET"])
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def customer_credit_customers():
    current_import = _latest_statement_import()
    if current_import is None:
        return render_template(
            "administration/customer_credit_customers.html",
            current_import=None,
            customers=[],
            search="",
            total_exposure=Decimal("0"),
        )

    search = (request.args.get("q") or "").strip()
    customers = _customer_credit_rows(current_import.id)
    if search:
        folded = search.casefold()
        customers = [
            item for item in customers
            if folded in (item.customer_name or "").casefold()
            or folded in (item.source_customer_code or "").casefold()
        ]
    customers.sort(key=lambda item: item.balance, reverse=True)
    total_exposure = sum((item.balance for item in customers), Decimal("0"))
    logger.info(
        "Dashboard situazione clienti visualizzata: import_id=%s clienti=%s ricerca=%s",
        current_import.id, len(customers), bool(search),
    )
    return render_template(
        "administration/customer_credit_customers.html",
        current_import=current_import,
        customers=customers,
        search=search,
        total_exposure=total_exposure,
    )


@administration_bp.route("/customer-credit/<source_customer_code>", methods=["GET"])
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def customer_credit_detail(source_customer_code):
    current_import = _latest_statement_import()
    if current_import is None:
        abort(404)
    base_query = CustomerAccountEntry.query.filter_by(
        import_id=current_import.id,
        source_customer_code=source_customer_code,
    )
    customer = base_query.order_by(CustomerAccountEntry.row_number.asc()).first_or_404()
    all_entries = base_query.all()
    visible_ids = [entry.id for entry in open_account_entries(all_entries)]
    entries = base_query.filter(CustomerAccountEntry.id.in_(visible_ids)).order_by(
        CustomerAccountEntry.document_date.desc().nullslast(),
        CustomerAccountEntry.row_number.desc(),
    ).paginate(page=max(1, request.args.get("page", type=int) or 1), per_page=100, error_out=False)
    selectable_entries = [entry for entry in entries.items if is_selectable_settlement_item(entry)]
    entry_source_keys = {
        entry.id: account_entry_source_key(entry)
        for entry in selectable_entries
    }
    states_by_key = {}
    if entry_source_keys:
        item_states = CustomerAccountingItemState.query.filter(
            CustomerAccountingItemState.source_customer_code == source_customer_code,
            CustomerAccountingItemState.source_item_key.in_(set(entry_source_keys.values())),
        ).order_by(CustomerAccountingItemState.updated_at.desc()).all()
        for item_state in item_states:
            states_by_key.setdefault(item_state.source_item_key, item_state)
    entry_states = {
        entry_id: states_by_key.get(source_key)
        for entry_id, source_key in entry_source_keys.items()
    }
    totals = db.session.query(
        func.sum(case((CustomerAccountEntry.accounting_side == "D", CustomerAccountEntry.amount), else_=0)).label("debit"),
        func.sum(case((CustomerAccountEntry.accounting_side == "A", CustomerAccountEntry.amount), else_=0)).label("credit"),
        func.sum(CustomerAccountEntry.signed_amount).label("balance"),
    ).filter(
        CustomerAccountEntry.import_id == current_import.id,
        CustomerAccountEntry.source_customer_code == source_customer_code,
        CustomerAccountEntry.is_balance_relevant.is_(True),
    ).one()
    area = (request.args.get("area") or "").strip()
    zone = (request.args.get("zone") or "").strip()
    origin = (request.args.get("origin") or "").strip()
    back_url = (
        url_for("administration.customer_credit", area=area, zone=zone)
        if area and zone
        else url_for("administration.customer_credit_customers")
        if origin == "customers"
        else url_for("administration.customer_credit")
    )
    customer_history = _monthly_customer_credit_history(source_customer_code)
    aging = _customer_aging(all_entries)
    communication_contacts = _credit_communication_contacts(customer)
    return render_template(
        "settings/customer_account_statement_detail.html",
        current_import=current_import,
        customer=customer,
        entries=entries,
        totals=totals,
        back_url=back_url,
        area=area,
        zone=zone,
        origin=origin,
        customer_history=customer_history,
        customer_history_payload=[
            {"label": item["label"], "value": float(item["value"])}
            for item in customer_history
        ],
        aging=aging,
        aging_payload=[
            {"label": item["label"], "value": float(item["value"])}
            for item in aging["buckets"]
        ],
        communication_contacts=communication_contacts,
        credit_mail_available=_credit_account_available("creditmanagement"),
        pec_mail_available=_credit_account_available("pec"),
        selectable_entry_ids=set(entry_source_keys),
        entry_states=entry_states,
        manual_status_labels=MANUAL_ACCOUNTING_STATUS_LABELS,
        accounting_status_labels=ACCOUNTING_ITEM_STATUS_LABELS,
        payment_links=customer_links(customer.registry_id) if customer.registry_id else [],
        payment_link_status_labels=STATUS_LABELS,
        payment_link_accounting_labels=ACCOUNTING_LABELS,
    )


@administration_bp.post("/customer-credit/<source_customer_code>/item-status")
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def update_customer_credit_item_status(source_customer_code):
    requested_status = str(request.form.get("status") or "").strip()
    note = str(request.form.get("note") or "").strip()
    allowed_statuses = set(MANUAL_ACCOUNTING_STATUS_LABELS) | {"cleared"}
    if requested_status not in allowed_statuses:
        abort(400, description="Stato operativo non valido.")
    if not note:
        flash("Inserisci una nota per rendere tracciabile la segnalazione.", "warning")
        return _redirect_customer_credit_detail(source_customer_code)
    if len(note) > 2000:
        flash("La nota non può superare 2.000 caratteri.", "warning")
        return _redirect_customer_credit_detail(source_customer_code)

    entry_ids = []
    for raw_entry_id in request.form.getlist("entry_ids"):
        try:
            entry_id = int(raw_entry_id)
        except (TypeError, ValueError):
            abort(400, description="Movimento selezionato non valido.")
        if entry_id > 0 and entry_id not in entry_ids:
            entry_ids.append(entry_id)
    if not entry_ids:
        flash("Seleziona almeno una partita contabile.", "warning")
        return _redirect_customer_credit_detail(source_customer_code)

    current_import = _latest_statement_import()
    if current_import is None:
        abort(404)
    selected_entries = CustomerAccountEntry.query.filter(
        CustomerAccountEntry.import_id == current_import.id,
        CustomerAccountEntry.source_customer_code == source_customer_code,
        CustomerAccountEntry.id.in_(entry_ids),
    ).order_by(CustomerAccountEntry.id).with_for_update().all()
    open_ids = {entry.id for entry in open_account_entries(CustomerAccountEntry.query.filter_by(
        import_id=current_import.id, source_customer_code=source_customer_code,
    ).all())}
    if len(selected_entries) != len(entry_ids) or any(
        entry.id not in open_ids or not is_selectable_settlement_item(entry) for entry in selected_entries
    ):
        abort(400, description="Una o più righe non possono essere segnalate.")

    source_keys = {account_entry_source_key(entry) for entry in selected_entries}
    existing_states = CustomerAccountingItemState.query.filter(
        CustomerAccountingItemState.source_customer_code == source_customer_code,
        CustomerAccountingItemState.source_item_key.in_(source_keys),
    ).order_by(CustomerAccountingItemState.updated_at.desc()).all()
    states_by_key = {}
    for item_state in existing_states:
        states_by_key.setdefault(item_state.source_item_key, item_state)
    if any(item_state.payment_case_id is not None for item_state in states_by_key.values()):
        flash(
            "Una delle partite selezionate appartiene già a una pratica formale: gestiscila dalla pratica.",
            "warning",
        )
        return _redirect_customer_credit_detail(source_customer_code)

    now = datetime.now(timezone.utc)
    payment_case = None
    if requested_status == "under_review":
        registry_ids = {entry.registry_id for entry in selected_entries}
        if None in registry_ids or len(registry_ids) != 1:
            flash("Associa prima tutte le partite alla stessa anagrafica cliente per aprire la verifica nel Servizio clienti.", "warning")
            return _redirect_customer_credit_detail(source_customer_code)
        payment_case = CustomerPaymentCase(
            registry_id=next(iter(registry_ids)),
            created_by_user_id=current_user.id,
            case_type="payment_claim",
            status="under_review",
            currency="EUR",
            declared_amount=sum((Decimal(entry.signed_amount) for entry in selected_entries), Decimal("0.00")),
            note=note,
            submitted_at=now,
        )
        db.session.add(payment_case)
        db.session.flush()
        for entry in selected_entries:
            db.session.add(CustomerPaymentAllocation(
                case_id=payment_case.id,
                source_customer_code=source_customer_code,
                source_item_key=account_entry_source_key(entry),
                current_entry_id=entry.id,
                allocated_amount=entry.signed_amount,
                document_snapshot=account_entry_snapshot(entry),
            ))
        db.session.add(CustomerPaymentEvent(
            case_id=payment_case.id,
            actor_user_id=current_user.id,
            event_type="office_review_submitted",
            to_status="under_review",
            message="Verifica richiesta da Situazioni contabili clienti",
            event_metadata={"source": "office_manual", "document_count": len(selected_entries)},
        ))
    changed = 0
    for entry in selected_entries:
        source_key = account_entry_source_key(entry)
        item_state = states_by_key.get(source_key)
        if item_state is None:
            if requested_status == "cleared":
                continue
            item_state = CustomerAccountingItemState(
                registry_id=entry.registry_id,
                source_customer_code=source_customer_code,
                source_item_key=source_key,
                created_by_user_id=current_user.id,
                created_at=now,
            )
            db.session.add(item_state)
            states_by_key[source_key] = item_state
        item_state.registry_id = entry.registry_id or item_state.registry_id
        item_state.status = requested_status
        item_state.message = note
        item_state.source = "office_manual"
        item_state.updated_by_user_id = current_user.id
        item_state.updated_at = now
        item_state.last_seen_entry_id = entry.id
        if payment_case is not None:
            item_state.payment_case_id = payment_case.id
        changed += 1

    db.session.commit()
    if payment_case is not None:
        try:
            from config.tasks import notify_customer_payment_case_task

            notify_customer_payment_case_task.delay(payment_case.id)
            logger.info("Verifica ufficio accodata al Servizio clienti: pratica=%s cliente=%s", payment_case.id, source_customer_code)
        except Exception:
            logger.exception("Notifica verifica ufficio non accodata: pratica=%s", payment_case.id)
            db.session.add(CustomerPaymentEvent(
                case_id=payment_case.id,
                actor_user_id=current_user.id,
                event_type="office_notification_queue_failed",
                message="Notifica email non accodata; verifica disponibile nel Servizio clienti.",
            ))
            db.session.commit()
            flash("La verifica è nel Servizio clienti, ma non è stato possibile accodare la notifica email.", "warning")
    if requested_status == "cleared":
        message = f"Segnalazione rimossa da {changed} partit{'a' if changed == 1 else 'e'}."
    else:
        label = MANUAL_ACCOUNTING_STATUS_LABELS[requested_status]
        message = f"{changed} partit{'a aggiornata' if changed == 1 else 'e aggiornate'}: {label}."
    flash(message, "success")
    logger.info(
        "Stato operativo contabile aggiornato: cliente=%s stato=%s partite=%s utente=%s",
        source_customer_code, requested_status, changed, current_user.id,
    )
    return _redirect_customer_credit_detail(source_customer_code)


def _redirect_customer_credit_detail(source_customer_code):
    values = {
        "source_customer_code": source_customer_code,
        "page": max(1, request.form.get("page", type=int) or 1),
    }
    for name in ("area", "zone", "origin"):
        value = str(request.form.get(name) or "").strip()
        if value:
            values[name] = value
    return redirect(url_for("administration.customer_credit_detail", **values))


@administration_bp.route('/customer-credit/templates', methods=['GET', 'POST'])
@login_required
@role_required("office", roles=['office'])
def customer_credit_templates():
    if request.method == 'GET':
        return jsonify(ok=True, templates=[template_data(row) for row in template_rows().all()])
    payload = request.get_json(silent=True) or {}
    try:
        data = validate_template(payload)
    except ValueError as exc:
        return jsonify(ok=False, error=str(exc)), 400
    template_id = str(payload.get('id') or '')
    if template_id:
        row = AppPreference.query.filter_by(key=CREDIT_TEMPLATE_PREFIX + template_id).first()
        if row is None:
            return jsonify(ok=False, error='Template non trovato. Ricarica la lista.'), 404
        row.label = data['name']
        row.value_json = data
    else:
        row = new_template(data)
        db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, template=template_data(row))


@administration_bp.delete('/customer-credit/templates/<template_id>')
@login_required
@role_required("office", roles=['office'])
def delete_customer_credit_template(template_id):
    row = AppPreference.query.filter_by(key=CREDIT_TEMPLATE_PREFIX + template_id).first_or_404()
    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


@administration_bp.post("/customer-credit/<source_customer_code>/communications")
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def send_customer_credit_communication(source_customer_code):
    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action") or "preview").strip().lower()
    kind = str(payload.get("kind") or "").strip().lower()
    channel = str(payload.get("channel") or "").strip().lower()
    contact_id = payload.get("contact_id")
    test_mode = bool(payload.get("test_mode"))
    test_email = str(payload.get("test_email") or "").strip()
    manual_recipient = bool(payload.get("manual_recipient"))
    manual_email = str(payload.get("manual_email") or "").strip()

    if action not in {"preview", "send"}:
        return jsonify({"ok": False, "error": "Azione non valida."}), 400

    allowed = {
        "statement": {"email": ("email", "creditmanagement")},
        "reminder": {
            "email": ("email", "creditmanagement"),
            "pec": ("pec", "pec"),
        },
    }
    if kind not in allowed or channel not in allowed[kind]:
        return jsonify({"ok": False, "error": "Tipo di comunicazione o canale non valido."}), 400

    current_import = _latest_statement_import()
    if current_import is None:
        return jsonify({"ok": False, "error": "Nessuna situazione contabile disponibile."}), 404

    base_query = CustomerAccountEntry.query.filter_by(
        import_id=current_import.id,
        source_customer_code=source_customer_code,
    )
    customer = base_query.order_by(CustomerAccountEntry.row_number.asc()).first()
    if customer is None:
        return jsonify({"ok": False, "error": "Cliente non trovato nella situazione contabile."}), 404

    contact_type, account_code = allowed[kind][channel]
    contact = None
    if test_mode:
        parsed_email = parseaddr(test_email)[1]
        if not parsed_email or parsed_email != test_email or "@" not in parsed_email:
            return jsonify({"ok": False, "error": "Inserisci un indirizzo email di test valido."}), 400
        recipient = parsed_email
    elif manual_recipient:
        parsed_email = parseaddr(manual_email)[1]
        if not parsed_email or parsed_email != manual_email or "@" not in parsed_email:
            return jsonify({"ok": False, "error": "Inserisci un indirizzo destinatario valido."}), 400
        recipient = parsed_email
    else:
        if customer.registry_id is None:
            return jsonify({"ok": False, "error": "Cliente non collegato a un'anagrafica: inserisci il recapito manualmente."}), 404
        try:
            contact_id = int(contact_id)
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "Seleziona un destinatario valido."}), 400
        contact = BusinessRegistryContact.query.filter_by(
            id=contact_id,
            registry_id=customer.registry_id,
            contact_type=contact_type,
        ).first()
        if contact is None:
            return jsonify({"ok": False, "error": "Il recapito selezionato non appartiene al cliente."}), 400
        recipient = contact.value

    account = get_email_account(account_code, include_password=False, legacy_fallback=False)
    if not account or not account.get("is_enabled"):
        label = "PEC" if account_code == "pec" else "CreditManagement"
        return jsonify({"ok": False, "error": f"Account {label} non ancora configurato o disattivato."}), 409

    entries = open_account_entries(base_query.order_by(
        CustomerAccountEntry.document_date.asc().nullsfirst(),
        CustomerAccountEntry.row_number.asc(),
    ).all())
    totals = db.session.query(
        func.sum(case((CustomerAccountEntry.accounting_side == "D", CustomerAccountEntry.amount), else_=0)).label("debit"),
        func.sum(case((CustomerAccountEntry.accounting_side == "A", CustomerAccountEntry.amount), else_=0)).label("credit"),
        func.sum(CustomerAccountEntry.signed_amount).label("balance"),
    ).filter(
        CustomerAccountEntry.import_id == current_import.id,
        CustomerAccountEntry.source_customer_code == source_customer_code,
        CustomerAccountEntry.is_balance_relevant.is_(True),
    ).one()
    if kind == "reminder" and Decimal(totals.balance or 0) <= 0:
        return jsonify({"ok": False, "error": "Il cliente non presenta un saldo positivo da sollecitare."}), 409

    default_subject = (
        f"Estratto conto aggiornato - {customer.customer_name}"
        if kind == "statement"
        else f"Sollecito di pagamento - {customer.customer_name}"
    )
    template_id = str(payload.get('template_id') or '').strip()
    if template_id:
        row = AppPreference.query.filter_by(key=CREDIT_TEMPLATE_PREFIX + template_id).first()
        if row is None or (row.value_json or {}).get('kind') != kind:
            return jsonify(ok=False, error='Template non disponibile per questa comunicazione. Ricarica la lista.'), 400
    chosen_template = template_data(row) if template_id else None
    sender = account.get("default_sender") or account.get("username") or account_sender(account_code)
    signer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='customer-credit-pdf')

    if action == "preview":
        try:
            default_subject, pdf = communication_pdf(kind, customer, entries, totals.balance, chosen_template)
        except Exception:
            logger.exception('Generazione PDF credito fallita customer=%s kind=%s', source_customer_code, kind)
            return jsonify(ok=False, error='Impossibile generare il PDF. Controlla il template e riprova.'), 502
        filename = f"{'estratto-conto' if kind == 'statement' else 'sollecito'}-{customer.source_customer_code}.pdf"
        pdf_base64 = base64.b64encode(pdf).decode('ascii')
        pdf_token = signer.dumps(dict(pdf=pdf_base64, filename=filename, customer=source_customer_code,
                                     import_id=current_import.id, kind=kind, channel=channel, recipient=recipient, template_id=template_id, test_mode=test_mode))
        return jsonify({
            "ok": True,
            "preview": {
                "sender": sender,
                "recipient": recipient,
                "subject": f"[TEST] {default_subject}" if test_mode else default_subject,
                "pdf_base64": pdf_base64,
                "pdf_token": pdf_token,
                "filename": filename,
                "email_body": "Spett.le " + (customer.customer_name or '') + ",\n\nin allegato trovate " + ('la situazione contabile aggiornata.' if kind == 'statement' else 'il sollecito di pagamento.') + "\n\nCordiali saluti\nLD Enoteca",
                "test_mode": test_mode,
                "account": "PEC" if account_code == "pec" else "CreditManagement",
            },
        })

    subject = str(payload.get("subject") or default_subject).strip()[:255]
    email_body = str(payload.get('email_body') or '').strip()
    try:
        document = signer.loads(str(payload.get('pdf_token') or ''), max_age=900)
        expected = dict(customer=source_customer_code, import_id=current_import.id, kind=kind, channel=channel, recipient=recipient, template_id=template_id, test_mode=test_mode)
        if any(document.get(key) != value for key, value in expected.items()):
            raise BadSignature('Communication changed')
        pdf = base64.b64decode(document['pdf'], validate=True)
    except (BadSignature, SignatureExpired, ValueError, KeyError):
        return jsonify(ok=False, error='Anteprima scaduta o dati modificati. Genera nuovamente il PDF prima di inviare.'), 409
    if not subject or '\n' in subject or '\r' in subject:
        return jsonify({"ok": False, "error": "L'oggetto non può essere vuoto."}), 400
    if not email_body or len(email_body.encode("utf-8")) > 20_000:
        return jsonify({"ok": False, "error": "Il contenuto del messaggio non è valido o è troppo grande."}), 400
    if test_mode and not subject.startswith("[TEST]"):
        subject = f"[TEST] {subject}"

    message = Message(
        subject=subject,
        recipients=[recipient],
        sender=sender,
        body=email_body,
    )
    message.attach(document['filename'], 'application/pdf', pdf)
    try:
        result = send_account_mail(account_code, message)
    except Exception:
        logger.exception(
            "Invio comunicazione credito fallito customer=%s kind=%s channel=%s contact_id=%s",
            source_customer_code, kind, channel, contact.id if contact else None,
        )
        return jsonify({"ok": False, "error": "Invio non riuscito. Controlla la configurazione dell'account e riprova."}), 502

    logger.info(
        "Comunicazione credito inviata customer=%s import_id=%s kind=%s channel=%s contact_id=%s test_mode=%s manual_recipient=%s recipient=%s suppressed=%s",
        source_customer_code, current_import.id, kind, channel, contact.id if contact else None,
        test_mode, manual_recipient, recipient, bool(result.get("suppressed")),
    )
    return jsonify({
        "ok": True,
        "message": f"Comunicazione {'di test ' if test_mode else ''}inviata a {recipient}.",
        "suppressed": bool(result.get("suppressed")),
    })


def _payment_link_recipient(payload):
    recipient_type = str(payload.get("recipient_type") or "none").strip().lower()
    if recipient_type in {"", "none", "copy"}:
        return None
    if recipient_type == "email":
        email = _valid_email(payload.get("recipient_email"))
        if not email:
            raise ValueError("Inserisci un indirizzo email valido.")
        return {"type": "email", "email": email, "name": str(payload.get("recipient_name") or "").strip()[:255] or None}
    try:
        recipient_id = int(payload.get("recipient_id"))
    except (TypeError, ValueError):
        raise ValueError("Seleziona un destinatario valido.")
    if recipient_type == "user":
        user = User.query.get(recipient_id)
        if user is None or not _valid_email(user.email):
            raise ValueError("L'utente selezionato non dispone di un indirizzo email valido.")
        return {
            "type": "user", "email": user.email, "name": f"{user.name} {user.surname}".strip(),
            "user_id": user.id,
        }
    if recipient_type == "customer":
        registry = BusinessRegistry.query.filter_by(id=recipient_id, kind="customer", is_active=True).first()
        if registry is None:
            raise ValueError("Cliente non trovato.")
        requested_contact_id = payload.get("recipient_contact_id")
        query = BusinessRegistryContact.query.filter(
            BusinessRegistryContact.registry_id == registry.id,
            BusinessRegistryContact.contact_type == "email",
        )
        if requested_contact_id:
            try:
                query = query.filter(BusinessRegistryContact.id == int(requested_contact_id))
            except (TypeError, ValueError):
                raise ValueError("Recapito cliente non valido.")
        contact = query.order_by(BusinessRegistryContact.is_primary.desc(), BusinessRegistryContact.id.asc()).first()
        if contact is None or not _valid_email(contact.value):
            raise ValueError("Il cliente selezionato non dispone di un indirizzo email valido.")
        return {
            "type": "customer", "email": contact.value,
            "name": registry.display_name or registry.legal_name or registry.source_code,
            "registry_id": registry.id, "contact_id": contact.id,
        }
    raise ValueError("Tipo di destinatario non valido.")


def _queue_payment_link_delivery(payment_link, recipient):
    if not recipient:
        return None
    delivery = AdministrationPaymentLinkDelivery(
        payment_link_id=payment_link.id,
        requested_by_user_id=current_user.id,
        recipient_type=recipient["type"],
        recipient_user_id=recipient.get("user_id"),
        recipient_registry_id=recipient.get("registry_id"),
        recipient_name=recipient.get("name"),
        recipient_email=recipient["email"],
        status="queued",
    )
    db.session.add(delivery)
    db.session.commit()
    try:
        from config.tasks import send_administration_payment_link_task

        send_administration_payment_link_task.delay(delivery.id)
    except Exception as exc:
        logger.exception("Impossibile accodare invio PayByLink delivery=%s", delivery.id)
        delivery.status = "failed"
        delivery.error_message = f"Accodamento non riuscito: {str(exc)[:500]}"
        db.session.commit()
    return delivery


@administration_bp.get("/payment-links")
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def payment_links():
    expired_count = AdministrationPaymentLink.query.filter(
        AdministrationPaymentLink.status == "active",
        AdministrationPaymentLink.expires_at.isnot(None),
        AdministrationPaymentLink.expires_at <= datetime.now(timezone.utc),
    ).update({AdministrationPaymentLink.status: "expired"}, synchronize_session=False)
    if expired_count:
        db.session.commit()
    page = request.args.get("page", 1, type=int)
    show_archive = request.args.get("archived", "0") == "1"
    focus_link = request.args.get("link", type=int)
    link_query = AdministrationPaymentLink.query.options(
        selectinload(AdministrationPaymentLink.registry).raiseload("*"), selectinload(AdministrationPaymentLink.payment_case),
        selectinload(AdministrationPaymentLink.created_by), selectinload(AdministrationPaymentLink.deliveries),
    )
    selected_status = request.args.get("status", "all")
    if focus_link:
        link_query = link_query.filter(AdministrationPaymentLink.id == focus_link)
    if selected_status in STATUS_LABELS:
        link_query = link_query.filter(AdministrationPaymentLink.status == selected_status)
    else:
        selected_status = "all"
    search = str(request.args.get("q") or "").strip()[:100]
    if search:
        pattern = f"%{search}%"
        link_query = link_query.filter(db.or_(AdministrationPaymentLink.description.ilike(pattern),
            AdministrationPaymentLink.provider_order_id.ilike(pattern),
            AdministrationPaymentLink.registry.has(db.or_(BusinessRegistry.display_name.ilike(pattern), BusinessRegistry.source_code.ilike(pattern)))))
    if show_archive and not focus_link:
        link_query = link_query.filter(AdministrationPaymentLink.status.notin_(["active", "creating", "provider_uncertain"]))
    links = link_query.order_by(
        AdministrationPaymentLink.created_at.desc(), AdministrationPaymentLink.id.desc(),
    ).paginate(page=max(1, page), per_page=30, error_out=False)
    return render_template(
        "administration/payment_links.html",
        links=links,
        xpay_configured=bool(_nexi_api_key()) or _nexi_classic_configured(),
        xpay_paybylink_ready=bool(_nexi_api_key()) or _nexi_paybylink_classic_configured(),
        xpay_environment=_normalize_environment(current_app.config.get("NEXI_XPAY_ENVIRONMENT", "sandbox")),
        show_archive=show_archive, selected_status=selected_status, search=search,
        payment_link_status_labels=STATUS_LABELS, payment_link_accounting_labels=ACCOUNTING_LABELS,
    )


@administration_bp.get("/payment-links/result")
def payment_link_result():
    return render_template("administration/payment_link_result.html", cancelled=False)


@administration_bp.get("/payment-links/cancelled")
def payment_link_cancelled():
    return render_template("administration/payment_link_result.html", cancelled=True)


@administration_bp.get("/payment-links/recipients")
@login_required
@role_required("office", roles=["office"])
def payment_link_recipients():
    recipient_type = str(request.args.get("type") or "").strip().lower()
    search = str(request.args.get("q") or "").strip()[:100]
    if len(search) < 2:
        return jsonify({"ok": True, "items": []})
    pattern = f"%{search}%"
    if recipient_type == "user":
        users = User.query.filter(
            db.or_(User.name.ilike(pattern), User.surname.ilike(pattern), User.email.ilike(pattern)),
        ).order_by(User.surname.asc(), User.name.asc()).limit(20).all()
        items = [
            {"id": user.id, "label": f"{user.name} {user.surname}", "email": user.email}
            for user in users if _valid_email(user.email)
        ]
    elif recipient_type == "customer":
        registries = BusinessRegistry.query.filter(
            BusinessRegistry.kind == "customer",
            BusinessRegistry.is_active.is_(True),
            db.or_(
                BusinessRegistry.display_name.ilike(pattern),
                BusinessRegistry.legal_name.ilike(pattern),
                BusinessRegistry.source_code.ilike(pattern),
            ),
        ).order_by(BusinessRegistry.display_name.asc()).limit(20).all()
        items = []
        for registry in registries:
            contacts = [
                contact for contact in registry.contacts
                if contact.contact_type == "email" and _valid_email(contact.value)
            ]
            if contacts:
                items.append({
                    "id": registry.id,
                    "label": registry.display_name or registry.legal_name or registry.source_code,
                    "code": registry.source_code,
                    "contacts": [{"id": item.id, "email": item.value, "label": item.label or item.contact_type.upper()} for item in contacts],
                })
    else:
        return jsonify({"ok": False, "error": "Tipo destinatario non valido."}), 400
    return jsonify({"ok": True, "items": items})


@administration_bp.get("/payment-links/customers")
@login_required
@role_required("office", roles=["office"])
def payment_link_customers():
    search = str(request.args.get("q") or "").strip()[:100]
    if len(search) < 2:
        return jsonify(ok=True, items=[])
    pattern = "%" + search + "%"
    rows = db.session.query(BusinessRegistry.id, BusinessRegistry.display_name, BusinessRegistry.legal_name, BusinessRegistry.source_code).filter(
        BusinessRegistry.kind == "customer", BusinessRegistry.is_active.is_(True),
        db.or_(BusinessRegistry.display_name.ilike(pattern), BusinessRegistry.legal_name.ilike(pattern), BusinessRegistry.source_code.ilike(pattern)),
    ).order_by(BusinessRegistry.display_name, BusinessRegistry.id).limit(30).all()
    return jsonify(ok=True, items=[dict(id=r.id, label=r.display_name or r.legal_name or r.source_code, code=r.source_code) for r in rows])


@administration_bp.post("/payment-links/<int:payment_link_id>/customer")
@login_required
@role_required("office", roles=["office"])
def associate_payment_link_customer(payment_link_id):
    link = AdministrationPaymentLink.query.filter_by(id=payment_link_id).with_for_update().first_or_404()
    try:
        associate_customer(link, (request.get_json(silent=True) or {}).get("registry_id"))
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify(ok=False, error=str(exc)), 400
    return jsonify(ok=True)


@administration_bp.post("/payment-links")
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def create_payment_link():
    classic_configured = _nexi_classic_configured()
    use_classic = classic_configured
    api_key = _nexi_api_key()
    if not use_classic and not api_key:
        return jsonify({"ok": False, "error": "Configura Alias e chiave MAC Nexi XPay nelle impostazioni."}), 409
    payload_in = request.get_json(silent=True) or {}
    amount = _parse_positive_amount(payload_in.get("amount"))
    description = str(payload_in.get("description") or "").strip()
    if amount is None:
        return jsonify({"ok": False, "error": "Inserisci un importo valido maggiore di zero."}), 400
    if not description or len(description) > 255:
        return jsonify({"ok": False, "error": "Inserisci una descrizione (massimo 255 caratteri)."}), 400
    try:
        recipient = _payment_link_recipient(payload_in)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    expires_at = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=23, minute=59, second=59, microsecond=0)
    payment_link = AdministrationPaymentLink(
        created_by_user_id=current_user.id,
        amount=amount,
        currency="EUR",
        description=description,
        status="creating",
        provider="nexi_xpay_classic" if use_classic else "nexi_xpay",
        provider_environment=_normalize_environment(current_app.config.get("NEXI_XPAY_ENVIRONMENT")),
        expires_at=expires_at,
    )
    registry_id = payload_in.get("registry_id")
    if registry_id not in (None, ""):
        try:
            associate_customer(payment_link, registry_id)
        except ValueError as exc:
            db.session.rollback()
            return jsonify(ok=False, error=str(exc)), 400
    db.session.add(payment_link)
    db.session.flush()
    payment_link.provider_order_id = f"PL{_base36(payment_link.id)}"
    db.session.commit()

    amount_minor = str(int((amount * 100).quantize(Decimal("1"))))
    provider_payload = {
        "order": {
            "orderId": payment_link.provider_order_id,
            "amount": amount_minor,
            "currency": "EUR",
            "description": description,
            "customField": payment_link.public_id[:255],
        },
        "paymentSession": {
            "actionType": "PAY",
            "amount": amount_minor,
            "captureType": "IMPLICIT",
            "language": "ita",
            "resultUrl": _public_url("administration.payment_link_result"),
            "cancelUrl": _public_url("administration.payment_link_cancelled"),
            "notificationUrl": _public_url("administration.payment_link_nexi_notification"),
            "expirationDate": expires_at.strftime("%Y-%m-%d"),
        },
    }
    if recipient and recipient.get("email"):
        provider_payload["customerInfo"] = {"cardHolderEmail": recipient["email"]}
    try:
        if use_classic:
            classic = NexiXPayClassic.from_app()
            result = classic.request_paymail(
                order_id=payment_link.provider_order_id,
                amount=amount_minor,
                result_url=_public_url("administration.payment_link_result"),
                timeout_hours=24,
                additional_params={"ldapp_payment_link": payment_link.public_id},
            )
            payment_link.provider = "nexi_xpay_classic"
            payment_link.provider_reference = payment_link.provider_order_id
            payment_link.provider_security_token = None
            payment_link.provider_reference = result.operation_id
            payment_link.payment_url = result.payment_url
        else:
            result = NexiXPayClient.from_app().create_paybylink(provider_payload)
            payment_link.provider_reference = result.link_id
            payment_link.provider_security_token = result.security_token
            payment_link.payment_url = result.payment_url
        payment_link.status = "active"
        payment_link.last_error = None
        db.session.commit()
    except NexiXPayUncertainError as exc:
        db.session.rollback()
        payment_link = AdministrationPaymentLink.query.get(payment_link.id)
        payment_link.status = "provider_uncertain"
        payment_link.last_error = str(exc)[:1000]
        db.session.commit()
        logger.error("Creazione PayByLink incerta id=%s order=%s", payment_link.id, payment_link.provider_order_id)
        return jsonify({"ok": False, "uncertain": True, "error": str(exc)}), 502
    except NexiXPayError as exc:
        db.session.rollback()
        payment_link = AdministrationPaymentLink.query.get(payment_link.id)
        payment_link.status = "failed"
        payment_link.last_error = str(exc)[:1000]
        db.session.commit()
        return jsonify({"ok": False, "error": str(exc)}), 502
    except Exception:
        db.session.rollback()
        logger.exception("Errore inatteso creazione PayByLink id=%s", payment_link.id)
        payment_link = AdministrationPaymentLink.query.get(payment_link.id)
        if payment_link:
            payment_link.status = "provider_uncertain"
            payment_link.last_error = "Errore tecnico durante il salvataggio della risposta Nexi."
            db.session.commit()
        return jsonify({"ok": False, "uncertain": True, "error": "Esito Nexi incerto: non generare un secondo link."}), 502

    delivery = _queue_payment_link_delivery(payment_link, recipient)
    return jsonify({
        "ok": True,
        "item": {
            "id": payment_link.id,
            "url": payment_link.payment_url,
            "status": payment_link.status,
            "amount": str(payment_link.amount),
            "description": payment_link.description,
            "expires_at": payment_link.expires_at.isoformat() if payment_link.expires_at else None,
            "delivery": ({"id": delivery.id, "status": delivery.status, "email": delivery.recipient_email} if delivery else None),
        },
    }), 201


@administration_bp.post("/payment-links/<int:payment_link_id>/send")
@login_required
@role_required("office", roles=["office"])
@log_task(logger)
def send_payment_link(payment_link_id):
    payment_link = AdministrationPaymentLink.query.get_or_404(payment_link_id)
    if payment_link.status == "active" and payment_link.expires_at and payment_link.expires_at <= datetime.now(timezone.utc):
        payment_link.status = "expired"
        db.session.commit()
    if payment_link.status != "active" or not payment_link.payment_url:
        return jsonify({"ok": False, "error": "Il link non e' attivo e non puo' essere inviato."}), 409
    payload = request.get_json(silent=True) or {}
    try:
        recipient = _payment_link_recipient(payload)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    if recipient is None:
        return jsonify({"ok": False, "error": "Seleziona un destinatario email."}), 400
    delivery = _queue_payment_link_delivery(payment_link, recipient)
    return jsonify({"ok": True, "delivery": {"id": delivery.id, "status": delivery.status, "email": delivery.recipient_email}}), 202


@administration_bp.post("/payment-links/nexi/notification")
def payment_link_nexi_notification():
    if request.content_length is not None and request.content_length > 128 * 1024:
        abort(413)
    if not request.is_json:
        values = request.form.to_dict(flat=True) or request.args.to_dict(flat=True)
        order_id = str(values.get("codTrans") or "").strip()
        payment_link = AdministrationPaymentLink.query.filter_by(
            provider="nexi_xpay_classic", provider_order_id=order_id,
        ).with_for_update().first()
        if payment_link is None:
            abort(404)
        if payment_link.provider_environment and payment_link.provider_environment != _normalize_environment(current_app.config.get("NEXI_XPAY_ENVIRONMENT")):
            abort(400)
        expected_alias = str(current_app.config.get("NEXI_XPAY_ALIAS") or "").strip()
        if str(values.get("alias") or "").strip() != expected_alias:
            abort(400)
        try:
            expected_amount = int((Decimal(payment_link.amount) * 100).quantize(Decimal("1")))
            if int(str(values.get("importo") or "")) != expected_amount:
                abort(400)
        except (TypeError, ValueError, ArithmeticError):
            abort(400)
        if str(values.get("divisa") or "").upper() != payment_link.currency:
            abort(400)
        try:
            if not NexiXPayClassic.from_app().verify_response(values):
                abort(400)
        except NexiXPayError:
            abort(400)
        result = str(values.get("esito") or "").upper()
        if result == "OK":
            apply_status(payment_link, "paid", source="classic_notification")
        elif result in {"KO", "ANNULLO", "ERRORE"}:
            apply_status(payment_link, "cancelled" if result == "ANNULLO" else "failed", source="classic_notification")
        db.session.commit()
        return ("", 200)
    payload = request.get_json(silent=True)
    operation = payload.get("operation") if isinstance(payload, dict) else None
    if not isinstance(operation, dict):
        abort(400)
    order_id = str(operation.get("orderId") or "").strip()
    payment_link = AdministrationPaymentLink.query.filter_by(provider="nexi_xpay", provider_order_id=order_id).with_for_update().first()
    if payment_link is None:
        abort(404)
    supplied_token = str(payload.get("securityToken") or "")
    expected_token = str(payment_link.provider_security_token or "")
    if not expected_token or not hmac.compare_digest(supplied_token, expected_token):
        abort(400)
    event_id = str(payload.get("eventId") or "").strip()[:80]
    if event_id and event_id == payment_link.provider_last_event_id:
        return ("", 200)
    if payment_link.provider_environment and payment_link.provider_environment != _normalize_environment(current_app.config.get("NEXI_XPAY_ENVIRONMENT")):
        abort(400)
    try:
        apply_v2_operation(payment_link, operation, source="notification", event_id=event_id)
    except NexiXPayError:
        db.session.rollback()
        abort(400)
    db.session.commit()
    return ("", 200)
