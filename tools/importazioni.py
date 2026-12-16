import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import selectinload

from tools.ps_util import get_product_ids, get_product_images, get_product_payload
from extensions import db
from models import (
    AppPreference,
    Articoli,
    Barcode,
    BusinessRegistry,
    BusinessRegistryContact,
    CustomerAccountEntry,
    CustomerAccountStatementImport,
    CashCustomer,
    CashCustomerAlias,
    CourierIntegration,
    Giacenza,
    Importazione,
    ProductAsset,
    ProductPlatformField,
    ProductPlatformLink,
)
from flask import current_app, jsonify
from tools.log_utils import log_task, get_logger
from tools.import_transfer_config import configured_source_file, configured_trace_path
from tools.matrixws_client import (
    MatrixWSConfig,
    MatrixWSError,
    call_sync as call_matrixws_sync,
    renew_secret as renew_matrixws_secret,
    wait_for_async_result as wait_for_matrixws_async_result,
)
from tools.preferences import get_definition_map, load_preferences_into_app_config
from tools.customer_account_rows import customer_statement_row_is_balance_relevant

logger = get_logger('importazioni')


def _read_teamsystem_trace(trace_path):
    data = trace_path.read_bytes()
    if len(data) < 900 or len(data) % 300:
        raise ValueError(f"Tracciato {trace_path.name} non valido: lunghezza inattesa")

    fields = {}
    for offset in range(600, len(data), 300):
        record = data[offset:offset + 300]
        name = record[31:56].decode("latin1").strip()
        start = int.from_bytes(record[56:58], "big")
        end = int.from_bytes(record[58:60], "big")
        field_type = record[60:66].decode("latin1").strip()
        if name and start > 0 and end >= start:
            fields[name] = {"start": start, "end": end, "type": field_type}
    if not fields:
        raise ValueError(f"Il tracciato {trace_path.name} non contiene campi")
    return fields


def _teamsystem_text(row, field):
    definition = field
    return row[definition["start"] - 1:definition["end"]].decode("cp1252", "replace").strip()


def _teamsystem_decimal(raw_value):
    raw = (raw_value or "").strip()
    if not raw:
        return Decimal("0.00")
    sign = Decimal("-1") if raw.endswith("-") else Decimal("1")
    digits = re.sub(r"\D", "", raw[:-1] if raw[-1:] in "+-" else raw)
    return (Decimal(digits or "0") / Decimal("100") * sign).quantize(Decimal("0.01"))


def _teamsystem_date(raw_value):
    raw = (raw_value or "").strip()
    if not raw or set(raw) == {"0"}:
        return None
    try:
        return datetime.strptime(raw, "%y%m%d").date()
    except ValueError as exc:
        raise ValueError(f"Data TeamSystem non valida: {raw}") from exc


def _sha256_text(value) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if raw == "":
        return None
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _find_conflict_rule(conflict_type, entity_key, field, csv_value, db_value, context=None):
    from models import ImportConflictResolution
    if context is not None:
        return context.rule(conflict_type,entity_key,field,csv_value,db_value)

    db_hash = _sha256_text(db_value)
    csv_hash = _sha256_text(csv_value)

    always_rule = (
        ImportConflictResolution.query
        .filter_by(
            type=conflict_type,
            entity_key=str(entity_key),
            field=str(field),
            mode="ALWAYS",
        )
        .order_by(ImportConflictResolution.created_at.desc(), ImportConflictResolution.id.desc())
        .first()
    )
    conditional_rule = (
        ImportConflictResolution.query
        .filter_by(
            type=conflict_type,
            entity_key=str(entity_key),
            field=str(field),
            mode="CONDITIONAL",
            db_value_hash=db_hash,
            csv_value_hash=csv_hash,
        )
        .order_by(ImportConflictResolution.created_at.desc(), ImportConflictResolution.id.desc())
        .first()
    )
    candidates=[r for r in (always_rule,conditional_rule) if r is not None]
    return max(candidates,key=lambda r:(r.created_at,r.id)) if candidates else None


def _apply_import_conflict_resolution_if_available(conflict_type, entity_key, csv_obj, db_obj, articolo, counters):
    fields = sorted(set(list((csv_obj or {}).keys()) + list((db_obj or {}).keys())))
    if not fields:
        return False

    rules = [
        _find_conflict_rule(conflict_type, entity_key, field, csv_obj.get(field), db_obj.get(field))
        for field in fields
    ]
    if any(rule is None for rule in rules):
        return False

    actions = {rule.action for rule in rules}
    if len(actions) != 1:
        return False

    action = actions.pop()
    if action == "KEEP_DB":
        counters["unchanged"] += 1
        return True

    if action == "KEEP_CSV":
        if "descrizione" in csv_obj:
            articolo.descrizione = csv_obj.get("descrizione")
        if "descrizione_aggiuntiva" in csv_obj:
            articolo.descrizione_aggiuntiva = csv_obj.get("descrizione_aggiuntiva")
        if "prezzo" in csv_obj:
            articolo.prezzo = csv_obj.get("prezzo")
        counters["updated"] += 1
        return True

    return False


def _add_import_conflict_once(run, conflict_type, payload, counters, context=None):
    from models import ImportConflict

    existing = context.pending(conflict_type,payload) if context is not None else (
        ImportConflict.query
        .filter(
            ImportConflict.status == "pending",
            ImportConflict.type == conflict_type,
            ImportConflict.payload == payload,
        )
        .first()
    )
    if existing:
        counters["skipped"] += 1
        return existing, False

    conflict = ImportConflict(
        run_id=run.id,
        type=conflict_type,
        payload=payload,
        status="pending",
        created_at=datetime.utcnow(),
    )
    db.session.add(conflict)
    if context is not None:
        context.remember(conflict)
    counters["conflicts"] += 1
    return conflict, True


def _first_value(payload, *keys):
    for key in keys:
        value = payload.get(key) if isinstance(payload, dict) else None
        if value is not None and str(value).strip() != "":
            return value
    return None


def _first_nested_value(payload, *paths):
    for path in paths:
        value = payload
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
            if value is None:
                break
        if value is not None and str(value).strip() != "":
            return value
    return None


def _normalize_poleepo_product(product):
    external_id = _first_value(product, "id", "product_id", "external_id", "reference_id")
    cod_art = _first_value(product, "sku", "reference", "code", "cod_art", "source_id", "barcode")
    name = _first_value(product, "name", "title", "description", "label") or cod_art
    description = _first_value(product, "description", "long_description", "body", "html_description")
    short_description = _first_value(product, "short_description", "subtitle", "summary")
    price = _first_value(product, "price", "sell_price", "sale_price", "regular_price")
    external_url = _first_value(product, "url", "permalink", "link")

    images = []
    raw_images = _first_value(product, "images", "pictures", "media", "image")
    if isinstance(raw_images, str):
        images.append({"url": raw_images, "id": None, "filename": raw_images.rsplit("/", 1)[-1]})
    elif isinstance(raw_images, dict):
        url = _first_value(raw_images, "url", "src", "link")
        if url:
            images.append({
                "url": url,
                "id": _first_value(raw_images, "id", "image_id"),
                "filename": _first_value(raw_images, "filename", "name") or url.rsplit("/", 1)[-1],
            })
    elif isinstance(raw_images, list):
        for image in raw_images:
            if isinstance(image, str):
                images.append({"url": image, "id": None, "filename": image.rsplit("/", 1)[-1]})
            elif isinstance(image, dict):
                url = _first_value(image, "url", "src", "link")
                if url:
                    images.append({
                        "url": url,
                        "id": _first_value(image, "id", "image_id"),
                        "filename": _first_value(image, "filename", "name") or url.rsplit("/", 1)[-1],
                    })

    return {
        "external_id": str(external_id).strip() if external_id is not None else "",
        "cod_art": str(cod_art).strip() if cod_art is not None else "",
        "name": str(name).strip() if name is not None else "",
        "description": str(description or ""),
        "short_description": str(short_description or ""),
        "price": price,
        "external_url": external_url,
        "images": images,
        "raw_payload": product,
    }


def _decimal_or_zero(value):
    if value is None or value == "":
        return Decimal("0")
    if isinstance(value, dict):
        value = _first_value(value, "amount", "value", "price", "tax_included")
    try:
        return Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0")


def _upsert_platform_field(cod_art, platform, field_name, value_text, source_external_id=None, language="it"):
    field = ProductPlatformField.query.filter_by(
        cod_art=cod_art,
        platform=platform,
        field_name=field_name,
        language=language or "",
    ).first()
    if not field:
        field = ProductPlatformField(
            cod_art=cod_art,
            platform=platform,
            field_name=field_name,
            language=language or "",
        )
        db.session.add(field)
    field.value_text = value_text or ""
    field.source_external_id = str(source_external_id) if source_external_id is not None else None
    field.last_sync_at = datetime.utcnow()


def _upsert_remote_asset(cod_art, platform, image, sort_order=0):
    remote_url = image.get("url")
    if not remote_url:
        return None
    asset = ProductAsset.query.filter_by(
        cod_art=cod_art,
        asset_type="image",
        source_platform=platform,
        remote_url=remote_url,
    ).first()
    if not asset:
        asset = ProductAsset(
            cod_art=cod_art,
            asset_type="image",
            source_platform=platform,
            remote_url=remote_url,
        )
        db.session.add(asset)
    asset.source_external_id = str(image.get("id")) if image.get("id") is not None else None
    asset.original_filename = image.get("filename") or asset.original_filename
    asset.sort_order = sort_order
    return asset


def clean_text(text):
    if text:
        return text.encode('ascii', 'ignore').decode('ascii')
    return text


def _teamsystem_stock_integer(raw_value):
    """Converte un numerico TeamSystem con due decimali impliciti in intero."""
    raw = (clean_text(raw_value) or "").strip()
    if raw and not re.search(r"\d", raw):
        raise ValueError(f"Numerico TeamSystem non valido: {raw}")
    return int(_teamsystem_decimal(raw))


def _collect_stock_rows(reader, progress_callback=None):
    """Valida e aggrega completamente le giacenze prima di modificare il DB."""
    counters = {
        "total_rows": 0,
        "accepted_rows": 0,
        "aggregated_rows": 0,
        "invalid_rows": 0,
        "skipped_rows": 0,
        "unsupported_depot_rows": 0,
    }
    stock_by_code = {}
    seen_slots = set()
    try:
        total_rows = len(reader)
    except TypeError:
        total_rows = None

    for index, row in enumerate(reader):
        if index == 0:
            continue
        counters["total_rows"] += 1
        if len(row) < 4:
            counters["invalid_rows"] += 1
            continue
        try:
            cod_art = (clean_text(row[0]) or "").strip()
            quantity = _teamsystem_stock_integer(row[1])
            depot = _teamsystem_stock_integer(row[2])
            value_type = _teamsystem_stock_integer(row[3])
        except (InvalidOperation, TypeError, ValueError):
            counters["invalid_rows"] += 1
            continue
        if not cod_art or value_type != 1 or quantity == 0:
            counters["skipped_rows"] += 1
            continue
        field_name = {0: "giac_neg", 400: "giac_www"}.get(depot)
        if not field_name:
            counters["unsupported_depot_rows"] += 1
            continue

        slot = (cod_art, field_name)
        if slot in seen_slots:
            counters["aggregated_rows"] += 1
        seen_slots.add(slot)
        values = stock_by_code.setdefault(cod_art, {"giac_neg": 0, "giac_www": 0})
        values[field_name] += quantity
        counters["accepted_rows"] += 1
        if progress_callback and total_rows and index % 500 == 0:
            progress_callback(int((index / max(total_rows, 1)) * 80))

    rows = [
        {"cod_art": cod_art, **values}
        for cod_art, values in stock_by_code.items()
        if values["giac_neg"] != 0 or values["giac_www"] != 0
    ]
    counters["articles"] = len(rows)
    counters["total_giac_neg"] = sum(row["giac_neg"] for row in rows)
    counters["total_giac_www"] = sum(row["giac_www"] for row in rows)
    return rows, counters


def _diff_stock_rows(stock_rows, existing_rows):
    incoming = {row["cod_art"]: row for row in stock_rows}
    existing = {
        cod_art: {"giac_neg": giac_neg or 0, "giac_www": giac_www or 0}
        for cod_art, giac_neg, giac_www in existing_rows
    }
    created = [row for code, row in incoming.items() if code not in existing]
    changed = [
        row for code, row in incoming.items()
        if code in existing and (
            existing[code]["giac_neg"] != row["giac_neg"]
            or existing[code]["giac_www"] != row["giac_www"]
        )
    ]
    removed = [code for code in existing if code not in incoming]
    unchanged = len(incoming) - len(created) - len(changed)
    return created, changed, removed, unchanged


def _clean_registry_text(value):
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _clean_zero_value(value):
    value = _clean_registry_text(value)
    if not value:
        return None
    compact = re.sub(r"\D", "", value)
    if compact and set(compact) == {"0"}:
        return None
    if value in {"00000", "000000", "0000000", "00000000", "000000000", "000000000000000000"}:
        return None
    return value


def _field(row, index):
    return row[index].strip() if index < len(row) and row[index] is not None else ""


def _normalize_phone(*parts):
    joined = "".join(_clean_registry_text(part) or "" for part in parts)
    digits = re.sub(r"\D", "", joined)
    if not digits or set(digits) == {"0"} or len(digits) < 5:
        return None
    return digits


def _normalize_email(value):
    value = _clean_registry_text(value)
    if not value or "@" not in value:
        return None
    value = value.strip().strip(";,.").lower()
    return value if "@" in value else None


def _email_contact_type(value):
    lowered = (value or "").lower()
    if any(marker in lowered for marker in ("pec.", "legalmail", "postacertificata", "@pec")):
        return "pec"
    return "email"


def _split_vat_tax(primary_value, alternate_value=None):
    vat_number = None
    tax_code = None

    for value in (primary_value, alternate_value):
        value = _clean_zero_value(value)
        if not value:
            continue
        compact = re.sub(r"\s+", "", value).upper()
        digits = re.sub(r"\D", "", compact)
        if compact.isdigit() and len(digits) == 11 and not vat_number:
            vat_number = compact
        elif not tax_code:
            tax_code = compact

    return vat_number, tax_code


def _upsert_registry_contact(registry, contact_type, value, label=None, source_column=None, is_primary=False):
    if not value:
        return False

    existing = next(
        (
            contact
            for contact in registry.contacts
            if contact.contact_type == contact_type and contact.value == value
        ),
        None,
    )
    if existing:
        existing.label = label or existing.label
        existing.source_column = source_column or existing.source_column
        existing.is_primary = bool(existing.is_primary or is_primary)
        return False

    db.session.add(BusinessRegistryContact(
        registry=registry,
        contact_type=contact_type,
        value=value,
        label=label,
        source_column=source_column,
        is_primary=bool(is_primary),
    ))
    return True


def _sync_cash_customer_from_registry(registry, customer_by_code=None, customer_by_vat=None):
    if registry.kind != "customer":
        return None, False

    customer = None
    if registry.source_code:
        customer = (customer_by_code or {}).get(registry.source_code)
        if customer is None and customer_by_code is None:
            customer = CashCustomer.query.filter_by(codice_cliente=registry.source_code).first()
    if not customer and registry.vat_number:
        customer = (customer_by_vat or {}).get(registry.vat_number)
        if customer is None and customer_by_vat is None:
            customer = CashCustomer.query.filter_by(partita_iva=registry.vat_number).first()

    created = False
    if not customer:
        customer = CashCustomer(
            display_name=registry.display_name,
            ragione_sociale=registry.legal_name,
            partita_iva=registry.vat_number,
            codice_cliente=registry.source_code,
        )
        db.session.add(customer)
        created = True
    else:
        customer.display_name = registry.display_name or customer.display_name
        customer.ragione_sociale = registry.legal_name or customer.ragione_sociale
        customer.partita_iva = registry.vat_number or customer.partita_iva
        customer.codice_cliente = registry.source_code or customer.codice_cliente

    alias_value = registry.legal_name or registry.display_name
    if alias_value:
        exists = any(alias.alias == alias_value for alias in customer.aliases)
        if not exists:
            customer.aliases.append(CashCustomerAlias(alias=alias_value, alias_type="business"))

    if customer_by_code is not None and registry.source_code:
        customer_by_code[registry.source_code] = customer
    if customer_by_vat is not None and registry.vat_number:
        customer_by_vat[registry.vat_number] = customer

    return customer, created


def _parse_registry_row(row, kind):
    source_code = _clean_zero_value(_field(row, 2))
    legal_name = _clean_registry_text(_field(row, 3))
    if not source_code or not legal_name:
        return None

    vat_or_tax = _clean_zero_value(_field(row, 8))
    alternate_tax = _clean_zero_value(_field(row, 9))
    vat_number, tax_code = _split_vat_tax(vat_or_tax, alternate_tax)

    payload = {
        "source_record_type": _clean_registry_text(_field(row, 0)),
        "source_company_code": _clean_registry_text(_field(row, 1)),
        "columns": {
            "0": _clean_registry_text(_field(row, 0)),
            "1": _clean_registry_text(_field(row, 1)),
            "2": source_code,
            "3": legal_name,
            "4": _clean_registry_text(_field(row, 4)),
            "5": _clean_registry_text(_field(row, 5)),
            "6": _clean_registry_text(_field(row, 6)),
            "7": _clean_registry_text(_field(row, 7)),
            "8": vat_or_tax,
            "9": alternate_tax,
            "22": _clean_zero_value(_field(row, 22)),
            "23": _clean_registry_text(_field(row, 23)),
            "24": _clean_zero_value(_field(row, 24)),
            "25": _clean_registry_text(_field(row, 25)),
            "26": _clean_registry_text(_field(row, 26)),
            "52": _clean_registry_text(_field(row, 52)),
            "53": _clean_registry_text(_field(row, 53)),
            "54": _clean_registry_text(_field(row, 54)),
            "55": _clean_registry_text(_field(row, 55)),
            "130": _clean_registry_text(_field(row, 130)),
            "160": _clean_registry_text(_field(row, 160)),
            "203": _clean_registry_text(_field(row, 203)),
        },
    }

    return {
        "kind": kind,
        "source": "teamsystem",
        "source_record_type": _clean_registry_text(_field(row, 0)),
        "source_company_code": _clean_registry_text(_field(row, 1)),
        "source_code": source_code,
        "display_name": legal_name,
        "legal_name": legal_name,
        "vat_number": vat_number,
        "tax_code": tax_code,
        "address": _clean_registry_text(_field(row, 4)) or _clean_registry_text(_field(row, 163)),
        "zip_code": _clean_zero_value(_field(row, 5)),
        "city": _clean_registry_text(_field(row, 6)),
        "province": _clean_registry_text(_field(row, 7)),
        "country": "IT",
        "category_code": _clean_zero_value(_field(row, 22)),
        "category_description": _clean_registry_text(_field(row, 23)),
        "subcategory_code": _clean_zero_value(_field(row, 24)),
        "subcategory_description": _clean_registry_text(_field(row, 25)),
        "source_payload": payload,
        "contacts": [
            ("phone", _normalize_phone(_field(row, 52), _field(row, 53)), "telefono", "52+53", True),
            ("fax", _normalize_phone(_field(row, 54), _field(row, 55)), "fax", "54+55", False),
            ("mobile", _normalize_phone(_field(row, 130)), "cellulare", "130", False),
        ],
        "emails": [
            (_normalize_email(_field(row, 160)), "email/pec principale", "160", True),
            (_normalize_email(_field(row, 203)), "email/pec alternativa", "203", False),
        ],
    }


def _registry_import_counters():
    return {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
        "contacts_created": 0,
        "cash_customers_created": 0,
        "skipped": 0,
        "total_rows": 0,
    }


def _upsert_registry_rows(
    parsed_rows,
    kind,
    counters,
    *,
    task_id=None,
    task_name="Importazione anagrafiche",
    progress_offset=0,
    progress_span=50,
):
    from tools.redis_utils import update_task, status_string

    source_codes = [parsed["source_code"] for parsed in parsed_rows]
    registry_by_key = {
        (registry.kind, registry.source, registry.source_code): registry
        for registry in BusinessRegistry.query.filter(
            BusinessRegistry.kind == kind,
            BusinessRegistry.source == "teamsystem",
            BusinessRegistry.source_code.in_(source_codes or [""]),
        ).all()
    }

    customer_by_code = None
    customer_by_vat = None
    if kind == "customer":
        vat_numbers = [parsed["vat_number"] for parsed in parsed_rows if parsed.get("vat_number")]
        customers = (
            CashCustomer.query.options(selectinload(CashCustomer.aliases))
            .filter(
                db.or_(
                    CashCustomer.codice_cliente.in_(source_codes or [""]),
                    CashCustomer.partita_iva.in_(vat_numbers or [""]),
                )
            )
            .all()
        )
        customer_by_code = {customer.codice_cliente: customer for customer in customers if customer.codice_cliente}
        customer_by_vat = {customer.partita_iva: customer for customer in customers if customer.partita_iva}

    with db.session.no_autoflush:
        for index, parsed in enumerate(parsed_rows):
            registry_key = (kind, parsed["source"], parsed["source_code"])
            registry = registry_by_key.get(registry_key)

            created = False
            if not registry:
                registry = BusinessRegistry(
                    kind=kind,
                    source=parsed["source"],
                    source_code=parsed["source_code"],
                    display_name=parsed["display_name"],
                    legal_name=parsed["legal_name"],
                )
                db.session.add(registry)
                registry_by_key[registry_key] = registry
                created = True

            changed = created
            for field in (
                "source_record_type",
                "source_company_code",
                "display_name",
                "legal_name",
                "vat_number",
                "tax_code",
                "address",
                "zip_code",
                "city",
                "province",
                "country",
                "category_code",
                "category_description",
                "subcategory_code",
                "subcategory_description",
                "area_code",
                "area_description",
                "zone_code",
                "zone_description",
                "statistical_code_1",
                "statistical_description_1",
                "statistical_code_2",
                "statistical_description_2",
                "statistical_code_3",
                "statistical_description_3",
                "statistical_code_4",
                "statistical_description_4",
                "statistical_code_5",
                "statistical_description_5",
                "listino_prezzo",
                "source_payload",
            ):
                if field not in parsed:
                    continue
                value = parsed[field]
                if getattr(registry, field) != value:
                    setattr(registry, field, value)
                    changed = True
            registry.is_active = True

            for contact_type, value, label, source_column, is_primary in parsed["contacts"]:
                if _upsert_registry_contact(registry, contact_type, value, label, source_column, is_primary):
                    counters["contacts_created"] += 1

            for value, label, source_column, is_primary in parsed["emails"]:
                if value:
                    contact_type = _email_contact_type(value)
                    if _upsert_registry_contact(registry, contact_type, value, label, source_column, is_primary):
                        counters["contacts_created"] += 1

            if kind == "customer":
                _, customer_created = _sync_cash_customer_from_registry(registry, customer_by_code, customer_by_vat)
                if customer_created:
                    counters["cash_customers_created"] += 1

            if created:
                counters["created"] += 1
            elif changed:
                counters["updated"] += 1
            else:
                counters["unchanged"] += 1

            if index % 100 == 0:
                progress = progress_offset + int((index / max(len(parsed_rows), 1)) * progress_span)
                update_task(task_id, task_name, progress, status_string["update"])
                db.session.flush()

    db.session.flush()
    return counters


def _import_registry_file(file_name, kind, task_id=None, task_name="Importazione anagrafiche", progress_offset=0, progress_span=50):
    from routes.esportazioni_teamsystem import serve_risorsa

    file_csv = serve_risorsa(file_name)
    logger.info(
        "File anagrafiche %s richiesto=%s risolto=%s",
        kind,
        file_name,
        file_csv,
    )

    counters = _registry_import_counters()
    with open(file_csv, "r", encoding="utf-8-sig", errors="ignore", newline="") as csvfile:
        rows = list(csv.reader(csvfile, delimiter="\t"))

    parsed_rows = []
    for row in rows:
        parsed = _parse_registry_row(row, kind)
        if parsed:
            parsed_rows.append(parsed)
        else:
            counters["skipped"] += 1

    counters["total_rows"] = len(rows)
    counters["source"] = f"file:{file_name}"
    logger.info("Import anagrafiche %s: lette %s righe da %s", kind, counters["total_rows"], file_csv)
    _upsert_registry_rows(
        parsed_rows,
        kind,
        counters,
        task_id=task_id,
        task_name=task_name,
        progress_offset=progress_offset,
        progress_span=progress_span,
    )

    logger.info("Import anagrafiche %s completato: %s", kind, counters)
    return counters


def _matrixws_value(row, key):
    return _clean_registry_text(row.get(key))


def _canonical_matrixws_registry_code(value):
    """Allinea il codice REST al formato a 5 cifre usato dagli export TeamSystem."""
    value = _clean_zero_value(value)
    if value and value.isdigit():
        return value.zfill(5)
    return value


def _canonical_matrixws_customer_code(value):
    """Compatibilita' con il nome usato dai controlli dell'import clienti."""
    return _canonical_matrixws_registry_code(value)


def _parse_matrixws_registry_row(row, kind):
    record_type_by_kind = {"customer": "1", "supplier": "2"}
    expected_record_type = record_type_by_kind.get(kind)
    if expected_record_type is None:
        raise ValueError(f"Tipo anagrafica MATRIXWS non supportato: {kind}")
    if _matrixws_value(row, "CF-TIPO|100002|") != expected_record_type:
        return None

    source_code = _canonical_matrixws_registry_code(row.get("CFCOD"))
    legal_name = _matrixws_value(row, "ANRASO|100003|")
    if not source_code or not legal_name:
        return None

    vat_number, tax_code = _split_vat_tax(
        _matrixws_value(row, "ANPIVA|100003|"),
        _matrixws_value(row, "ANCOFI|100003|"),
    )
    country_code = _matrixws_value(row, "ANPAESE|100003|")

    parsed = {
        "kind": kind,
        "source": "teamsystem",
        "source_record_type": _matrixws_value(row, "CF-TIPO|100002|"),
        "source_company_code": "1",
        "source_code": source_code,
        "display_name": legal_name,
        "legal_name": legal_name,
        "vat_number": vat_number,
        "tax_code": tax_code,
        "address": _matrixws_value(row, "ANIND|100003|"),
        "zip_code": _clean_zero_value(row.get("ANCAP|100003|")),
        "city": _matrixws_value(row, "ANCITTA|100003|"),
        "province": _matrixws_value(row, "ANPROV|100003|"),
        "country": "IT" if country_code in {"", "0"} else country_code,
        "category_code": _clean_zero_value(row.get("CF-CATE|100002|")),
        "subcategory_code": _clean_zero_value(row.get("CF-SCATE|100002|")),
        "area_code": _clean_zero_value(row.get("CF-AREA|100002|")),
        "zone_code": _clean_zero_value(row.get("CF-ZONA|100002|")),
        "statistical_code_1": _matrixws_value(row, "CF-STAT1|100002|"),
        "statistical_code_2": _matrixws_value(row, "CF-STAT2|100002|"),
        "statistical_code_3": _matrixws_value(row, "CF-STAT3|100002|"),
        "statistical_code_4": _matrixws_value(row, "CF-STAT4|100002|"),
        "statistical_code_5": _matrixws_value(row, "CF-STAT5|100002|"),
        "source_payload": {
            "source": "matrixws",
            "service": "500001",
            "schema": "1",
            "row": row,
        },
        "contacts": [
            ("phone", _normalize_phone(row.get("ANTELEFONO|100003|")), "telefono", "ANTELEFONO", True),
        ],
        "emails": [
            (_normalize_email(row.get("ANEMAIL|100003|")), "email principale", "ANEMAIL", True),
        ],
    }
    if kind == "customer" and "CF-PRLIST|100002|" in row:
        raw_price_list = _clean_zero_value(row.get("CF-PRLIST|100002|"))
        parsed["listino_prezzo"] = "prezzo1" if raw_price_list == "1" else "prezzo3"
    return parsed


def _parse_matrixws_customer_row(row):
    return _parse_matrixws_registry_row(row, "customer")


def _save_renewed_matrixws_secret(secret):
    definition = get_definition_map()["matrixws.secret"]
    row = AppPreference.query.filter_by(key=definition.key).first()
    if row is None:
        row = AppPreference(
            key=definition.key,
            category=definition.category,
            label=definition.label,
            description=definition.description,
            value_type=definition.value_type,
            sort_order=definition.sort_order,
        )
        db.session.add(row)
    else:
        row.category = definition.category
        row.label = definition.label
        row.description = definition.description
        row.value_type = definition.value_type
        row.sort_order = definition.sort_order
    row.secret_value = secret
    row.value_text = None
    row.value_json = None
    db.session.commit()
    load_preferences_into_app_config(current_app._get_current_object())


def _matrixws_response_rows(result):
    if result["status_code"] != 200 or not isinstance(result.get("json"), dict):
        raise MatrixWSError(
            f"MATRIXWS ha risposto con stato HTTP {result['status_code']} durante l'importazione anagrafiche.",
            kind="response",
            details={
                "status_code": result["status_code"],
                "response": result.get("json") if result.get("json") is not None else result.get("text"),
            },
        )

    body = result["json"]
    rows = body.get("dati")
    if body.get("status") == "error" or not isinstance(rows, list):
        error = body.get("error") if isinstance(body.get("error"), dict) else {}
        description = error.get("description") or "Risposta MATRIXWS priva dell'elenco anagrafiche."
        raise MatrixWSError(str(description), kind="application_response", details=error)
    if rows and isinstance(rows[0], dict) and isinstance(rows[0].get("error"), dict):
        error = rows[0]["error"]
        raise MatrixWSError(
            str(error.get("description") or "MATRIXWS ha restituito un errore applicativo."),
            kind="application_response",
            details=error,
        )
    return [row for row in rows if isinstance(row, dict)]


def compare_matrixws_customer_statements(response_body):
    """Confronta i record 500005 con EC_CLI dopo la normalizzazione dei tracciati.

    Il servizio 500005 restituisce la vista completa delle scadenze e delle causali, mentre EC_CLI
    e' uno snapshot gia' filtrato dall'esportazione. Il confronto quindi non
    assume che i conteggi coincidano: misura sovrapposizioni con chiavi via via
    meno restrittive e mostra i campi che condividono davvero gli stessi valori.
    """
    from routes.esportazioni_teamsystem import serve_risorsa

    file_name = configured_source_file("customer_statements")
    trace_path = configured_trace_path("customer_statements")
    if trace_path is None or not trace_path.is_file():
        raise ValueError("Nessun tracciato EC_CLI configurato per il confronto")
    file_path = serve_risorsa(file_name)
    source_data = file_path and open(file_path, "rb").read()
    if not source_data:
        raise ValueError(f"Il file {file_name} e' vuoto")
    fields = _read_teamsystem_trace(trace_path)
    rows = response_body.get("dati") if isinstance(response_body, dict) else None
    rows = [row for row in (rows or []) if isinstance(row, dict)]
    expected = {
        "ECS-CODICE": "WKSCADWS-CODCF",
        "ECS-SCADE": "WKSCADWS-DTSCAD",
        "ECS-DATDOC": "WKSCADWS-DTDOC",
        "ECS-NUMDOC": "WKSCADWS-NRDOC",
        "ECS-IMPORTO-EUR": "WKSCADWS-IMPEFF",
        "ECS-TIPO-EFF": "WKSCADWS-TEFF",
        "ECS-STATO-EFF": "WKSCADWS-STATO-EFF",
        "ECS-CAUSALE": "WKSCADWS-CAUSALE",
    }
    file_fields = set(fields)
    matrix_fields = {key for row in rows for key in row}
    mapped = {file_key: matrix_key for file_key, matrix_key in expected.items() if matrix_key in matrix_fields}
    field_aliases = {
        "ECS-CODICE": ("CODCF", "CODICE", "CFCOD", "CODCLI"),
        "ECS-SCADE": ("DTSCAD", "SCADE", "DATASCADENZA"),
        "ECS-DATDOC": ("DTDOC", "DATDOC", "DATADOC"),
        "ECS-NUMDOC": ("NRDOC", "NUMDOC"),
        "ECS-IMPORTO-EUR": ("IMPEFF", "IMPORTO", "IMP"),
        "ECS-TIPO-EFF": ("TEFF", "TIPOEFF"),
        "ECS-STATO-EFF": ("STATOEFF", "STATO"),
        "ECS-CAUSALE": ("CAUSALE", "CAUSPORT", "CAUSCONT", "CAUS"),
    }
    alternate_field_candidates = {}
    for file_key, matrix_key in expected.items():
        if matrix_key in matrix_fields:
            continue
        aliases = field_aliases.get(file_key, ())
        candidates = sorted(
            field
            for field in matrix_fields
            if any(alias in re.sub(r"[^A-Z0-9]", "", field.upper()) for alias in aliases)
        )
        if candidates:
            alternate_field_candidates[file_key] = candidates
            # Le etichette descrittive sono sufficienti quando il candidato e'
            # unico: in questo modo il confronto verifica i dati reali anche
            # se l'export non espone i nomi tecnici WKSCADWS-*.
            if len(candidates) == 1:
                mapped[file_key] = candidates[0]
    record_length = max(item["end"] for item in fields.values())
    all_file_rows = source_data.splitlines()
    file_rows = [row for row in all_file_rows if len(row) == record_length]

    def normalize_text(value):
        value = unicodedata.normalize("NFKD", str(value or ""))
        value = "".join(char for char in value if not unicodedata.combining(char))
        return " ".join(value.upper().strip().split())

    def normalize_code(value):
        raw = normalize_text(value)
        return str(int(raw or "0")) if raw.isdigit() else (raw.lstrip("0") or "0")

    def normalize_date(value):
        raw = normalize_text(value).replace("-", "").replace("/", "").replace(".", "")
        if not raw or set(raw) == {"0"}:
            return ""
        for fmt in ("%Y%m%d", "%d%m%Y", "%y%m%d"):
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                continue
        return raw

    def normalize_amount(value, *, file_value=False):
        raw = str(value or "").strip().replace(" ", "")
        if not raw:
            return "0.00"
        if file_value:
            return f"{_teamsystem_decimal(raw):.2f}"
        if "," in raw and "." in raw:
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", ".")
        try:
            return f"{Decimal(raw):.2f}"
        except (InvalidOperation, ValueError):
            return normalize_text(value)

    def normalize_field(file_key, value, *, file_value=False):
        if file_key == "ECS-CODICE":
            return normalize_code(value)
        if file_key in {"ECS-SCADE", "ECS-DATDOC"}:
            return normalize_date(value)
        if file_key == "ECS-IMPORTO-EUR":
            return normalize_amount(value, file_value=file_value)
        if file_key == "ECS-NUMDOC":
            raw = normalize_text(value)
            return raw.lstrip("0") or "0" if raw.isdigit() else raw
        return normalize_text(value)

    def file_projection(row):
        return {
            key: normalize_field(key, _teamsystem_text(row, fields[key]), file_value=True)
            for key in mapped
            if key in fields
        }

    def matrix_projection(row):
        return {
            file_key: normalize_field(file_key, row.get(matrix_key))
            for file_key, matrix_key in mapped.items()
        }

    file_projections = [file_projection(row) for row in file_rows]
    matrix_projections = [matrix_projection(row) for row in rows]

    def projection_key(projection, names):
        return tuple(projection.get(name, "") for name in names)

    full_key_fields = [name for name in ("ECS-CODICE", "ECS-DATDOC", "ECS-NUMDOC", "ECS-IMPORTO-EUR") if name in mapped]
    identity_fields = [name for name in ("ECS-CODICE", "ECS-DATDOC", "ECS-NUMDOC") if name in mapped]
    code_date_fields = [name for name in ("ECS-CODICE", "ECS-DATDOC") if name in mapped]
    code_fields = ["ECS-CODICE"] if "ECS-CODICE" in mapped else []

    def overlap(names):
        if not names:
            return {"fields": [], "matched_rows": 0, "file_keys": 0, "matrix_keys": 0}
        file_counts = Counter(projection_key(row, names) for row in file_projections)
        matrix_counts = Counter(projection_key(row, names) for row in matrix_projections)
        matched = sum(min(count, matrix_counts[item]) for item, count in file_counts.items())
        return {"fields": names, "matched_rows": matched, "file_keys": len(file_counts), "matrix_keys": len(matrix_counts)}

    field_overlap = {}
    for file_key, matrix_key in mapped.items():
        file_values = Counter(row.get(file_key, "") for row in file_projections)
        matrix_values = Counter(row.get(file_key, "") for row in matrix_projections)
        common = set(file_values) & set(matrix_values)
        field_overlap[file_key] = {
            "matrixws_field": matrix_key,
            "file_distinct_values": len(file_values),
            "matrixws_distinct_values": len(matrix_values),
            "common_distinct_values": len(common),
            "common_rows_file": sum(file_values[value] for value in common),
            "common_rows_matrixws": sum(matrix_values[value] for value in common),
            "examples_common": sorted(common)[:5],
        }

    file_full = Counter(projection_key(row, full_key_fields) for row in file_projections) if full_key_fields else Counter()
    matrix_full = Counter(projection_key(row, full_key_fields) for row in matrix_projections) if full_key_fields else Counter()
    unmatched_matrix = []
    for index, projection in enumerate(matrix_projections):
        current_key = projection_key(projection, full_key_fields)
        if matrix_full[current_key] > file_full.get(current_key, 0) and len(unmatched_matrix) < 20:
            unmatched_matrix.append({"row": index + 1, "values": projection})
            matrix_full[current_key] -= 1

    missing_in_matrix = sorted(file_fields - set(mapped))
    missing_in_file = sorted(matrix_fields - set(mapped.values()))
    return {
        "file": {"name": file_name, "record_count": len(file_rows), "invalid_record_count": len(all_file_rows) - len(file_rows), "field_count": len(file_fields)},
        "matrixws": {"service": "500005/1", "record_count": len(rows), "field_count": len(matrix_fields)},
        "field_mapping": mapped,
        "alternate_field_candidates": alternate_field_candidates,
        "file_fields_missing_in_matrixws": missing_in_matrix,
        "matrixws_fields_without_file_equivalent": missing_in_file,
        "record_overlap": {
            "full_key": overlap(full_key_fields),
            "identity_without_amount": overlap(identity_fields),
            "code_and_document_date": overlap(code_date_fields),
            "code_only": overlap(code_fields),
        },
        "field_value_overlap": field_overlap,
        "matrixws_rows_without_full_file_match_sample": unmatched_matrix,
        "required_import_fields": {
            name: (name in file_fields and name in mapped)
            for name in (
                "ECS-CODICE", "ECS-RAGSOC", "ECS-SCADE", "ECS-DATAREG",
                "ECS-NUMDOC", "ECS-DATDOC", "ECS-IMPORTO-EUR", "ECS-DESCRIZIONE",
                "ECS-DESCRIAGG", "ECS-SEGNO", "ECS-TIPO", "ECS-NUMDOC-BIS",
                "ECS-NUMRATA", "ECS-CAUSALE", "ECS-NUMRIF",
            )
        },
        "normalization": "codici e numeri documento senza zeri iniziali; date convertite in ISO; importi convertiti in euro con due decimali; testo maiuscolo e senza accenti.",
        "note": "Confronto record e valori dopo normalizzazione; nessun dato operativo e' stato modificato.",
    }

def _parse_matrixws_article_decimal(value):
    """Converte i decimali MATRIXWS (virgola italiana) senza perdita silenziosa."""
    raw = str(value if value is not None else "").strip().replace(" ", "")
    if not raw:
        return Decimal("0.00")
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".")
    else:
        raw = raw.replace(",", ".")
    try:
        result = Decimal(raw)
        if not result.is_finite():
            raise ValueError('Valore non finito')
        return result
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Valore decimale MATRIXWS non valido: {value!r}") from exc


def _parse_matrixws_article_row(row):
    """Mappa il tracciato reale 500004/1 sui campi prezzo separati."""
    code = _clean_registry_text(row.get("M-CODMAG"))
    description = _clean_registry_text(row.get("M-DESCRIZIONE"))
    additional = _clean_registry_text(row.get("M-DESCRAGG")) or ""
    if not code or not description:
        return None
    prezzo_1 = _parse_matrixws_article_decimal(row.get("M-PREZZO(1)"))
    prezzo_3_raw = row.get("M-PREZZO(3)")
    prezzo_3 = _parse_matrixws_article_decimal(prezzo_3_raw) if prezzo_3_raw is not None and str(prezzo_3_raw).strip() else None
    costo_raw = row.get("M-COSTOULA")
    costo = _parse_matrixws_article_decimal(costo_raw) if costo_raw is not None and str(costo_raw).strip() else None
    iva_raw = row.get("M-ALIVA")
    aliquota_iva = _parse_matrixws_article_decimal(iva_raw) if iva_raw is not None and str(iva_raw).strip() else None
    return {
        "cod_art": code,
        "descrizione": description,
        "descrizione_aggiuntiva": additional,
        "prezzo_1": prezzo_1,
        "prezzo_3": prezzo_3,
        "costo": costo,
        "aliquota_iva": aliquota_iva,
        # Compatibilità con i consumatori esistenti: il vecchio prezzo era il prezzo 3.
        "prezzo": prezzo_3,
        "has_prezzo_1": "M-PREZZO(1)" in row,
        "has_prezzo_3": "M-PREZZO(3)" in row,
        "has_costo": "M-COSTOULA" in row,
        "has_aliquota_iva": "M-ALIVA" in row,
    }


def _fetch_matrixws_article_rows(*, renew_secret=True):
    payload = {
        "CodiceWS": "500004",
        "Schema": "1",
        "Versione": "20260001",
        "Operazione": "read",
        "Ditta": "1",
        "TabellaCampi": [],
    }
    config = MatrixWSConfig.from_app_config(current_app.config)
    try:
        result = wait_for_matrixws_async_result(
            config,
            payload,
            start_timeout=(5, 300),
            poll_timeout=(5, 180),
            poll_interval=2,
            max_wait=15 * 60,
        )
        secret_renewed = False
    except MatrixWSError as exc:
        if exc.kind != "unauthorized" or not renew_secret:
            raise
        renewed_secret = renew_matrixws_secret(config)
        _save_renewed_matrixws_secret(renewed_secret)
        config = MatrixWSConfig.from_app_config(current_app.config)
        result = wait_for_matrixws_async_result(
            config,
            payload,
            start_timeout=(5, 300),
            poll_timeout=(5, 180),
            poll_interval=2,
            max_wait=15 * 60,
        )
        secret_renewed = True
    rows = _matrixws_response_rows(result)
    if not rows:
        raise MatrixWSError(
            "MATRIXWS non ha restituito articoli dal servizio 500004/1.",
            kind="empty_response",
        )
    return rows, secret_renewed


def _fetch_matrixws_service_rows(service_code, *, renew_secret=True):
    payload = {
        "CodiceWS": str(service_code),
        "Schema": "1",
        "Versione": "20260001",
        "Operazione": "read",
        "Ditta": "1",
        "TabellaCampi": [],
    }
    config = MatrixWSConfig.from_app_config(current_app.config)
    try:
        result = wait_for_matrixws_async_result(
            config,
            payload,
            start_timeout=(5, 300),
            poll_timeout=(5, 180),
            poll_interval=2,
            max_wait=15 * 60,
        )
        secret_renewed = False
    except MatrixWSError as exc:
        if exc.kind != "unauthorized" or not renew_secret:
            raise
        renewed_secret = renew_matrixws_secret(config)
        _save_renewed_matrixws_secret(renewed_secret)
        config = MatrixWSConfig.from_app_config(current_app.config)
        result = wait_for_matrixws_async_result(
            config,
            payload,
            start_timeout=(5, 300),
            poll_timeout=(5, 180),
            poll_interval=2,
            max_wait=15 * 60,
        )
        secret_renewed = True
    rows = _matrixws_response_rows(result)
    if not rows:
        raise MatrixWSError(f"MATRIXWS non ha restituito dati dal servizio {service_code}/1.", kind="empty_response")
    return rows, secret_renewed


def _log_matrixws_import_error(label, exc):
    if isinstance(exc, MatrixWSError):
        diagnostics = exc.log_diagnostics(secrets=(current_app.config.get("MATRIXWS_SECRET"),))
        logger.error("Diagnostica MATRIXWS %s: %s", label, json.dumps(diagnostics, ensure_ascii=False))
    logger.exception("Errore importazione %s MATRIXWS", label)


def _matrixws_stock_quantity(value):
    quantity = _parse_matrixws_article_decimal(value)
    if quantity != quantity.to_integral_value():
        raise ValueError(f"Quantità giacenza frazionaria non supportata dal modello: {value!r}")
    return int(quantity)


def import_barcode_matrixws(task_id=None):
    """Importa i barcode da MATRIXWS 1006/1 ricostruendo lo snapshot Barcode."""
    from tools.redis_utils import clear_task_status, status_string, update_task
    task_name = "Importazione codici a barre MATRIXWS"
    update_task(task_id, task_name, 0, status_string["start"])
    counters = {"total_rows": 0, "inserted": 0, "duplicates": 0, "missing_article": 0, "skipped": 0}
    try:
        rows, secret_renewed = _fetch_matrixws_service_rows("1006")
        counters["total_rows"] = len(rows)
        barcode_rows = []
        seen = set()
        for row in rows:
            cod_art = _clean_registry_text(row.get("AM-CODMAGFOR2"))
            cod_bar = _clean_registry_text(row.get("WKC-BAR-COD|100237|"))
            if not cod_art or not cod_bar:
                counters["skipped"] += 1
                continue
            key = (cod_bar, cod_art)
            if key in seen:
                counters["duplicates"] += 1
                continue
            seen.add(key)
            barcode_rows.append({"cod_bar": cod_bar, "cod_art": cod_art})
        current_barcode_count = Barcode.query.count()
        if not barcode_rows:
            raise MatrixWSError("Import barcode bloccato: nessun codice valido ricevuto.", kind="empty_barcodes")
        if current_barcode_count >= 100 and len(barcode_rows) < int(current_barcode_count * 0.80):
            raise MatrixWSError(
                f"Snapshot barcode MATRIXWS anomalo: {len(barcode_rows)} codici contro {current_barcode_count} presenti.",
                kind="anomalous_barcode_snapshot",
            )
        db.session.query(Barcode).delete()
        if barcode_rows:
            db.session.execute(Barcode.__table__.insert(), barcode_rows)
            counters["missing_article"] = db.session.execute(db.text(
                """SELECT COUNT(*) FROM barcode b LEFT JOIN articoli a ON a.cod_art = b.cod_art WHERE a.cod_art IS NULL"""
            )).scalar() or 0
            db.session.execute(db.text(
                """UPDATE barcode b SET id_art = a.id_art FROM articoli a WHERE a.cod_art = b.cod_art"""
            ))
        counters["inserted"] = len(barcode_rows)
        counters["secret_renewed"] = secret_renewed
        db.session.commit()
        update_task(task_id, task_name, 100, status_string["end"])
        clear_task_status(task_id)
        registra_importazione("barcode", esito=True, messaggio="MATRIXWS 1006/1")
        return {"success": True, "message": "Codici a barre MATRIXWS importati.", "summary": counters}
    except Exception as exc:
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], exc)
        registra_importazione("barcode", esito=False, messaggio=str(exc))
        _log_matrixws_import_error("barcode", exc)
        return {"success": False, "error": str(exc), "summary": counters}


def import_giacenze_matrixws(task_id=None):
    """Importa lo snapshot giacenze da MATRIXWS 1002/1 per depositi 0 e 400."""
    from tools.redis_utils import clear_task_status, status_string, update_task
    task_name = "Importazione giacenze MATRIXWS"
    update_task(task_id, task_name, 0, status_string["start"])
    counters = {"total_rows": 0, "accepted_rows": 0, "invalid_rows": 0, "unsupported_depot_rows": 0}
    try:
        rows, secret_renewed = _fetch_matrixws_service_rows("1002")
        counters["total_rows"] = len(rows)
        from tools.matrixws_stock_snapshot import collect_matrixws_stock
        stock_rows, snapshot_counters = collect_matrixws_stock(rows)
        counters.update(snapshot_counters)
        existing_rows = db.session.query(Giacenza.cod_art, Giacenza.giac_neg, Giacenza.giac_www).all()
        if len(existing_rows) >= 100 and len(stock_rows) < int(len(existing_rows) * 0.80):
            raise RuntimeError(f"Snapshot MATRIXWS anomalo: {len(stock_rows)} articoli contro {len(existing_rows)} correnti")
        created, changed, removed, unchanged = _diff_stock_rows(stock_rows, existing_rows)
        counters.update({"created": len(created), "updated": len(changed), "removed": len(removed), "unchanged": unchanged,
                         "secret_renewed": secret_renewed})
        if created:
            db.session.execute(Giacenza.__table__.insert(), created)
        if changed:
            db.session.bulk_update_mappings(Giacenza, changed)
        for offset in range(0, len(removed), 500):
            Giacenza.query.filter(Giacenza.cod_art.in_(removed[offset:offset + 500])).delete(synchronize_session=False)
        db.session.execute(db.text("""UPDATE giacenza AS g SET id_art = a.id_art FROM articoli AS a WHERE a.cod_art = g.cod_art AND g.id_art IS NULL"""))
        counters["missing_articles"] = db.session.execute(db.text("SELECT COUNT(*) FROM giacenza WHERE id_art IS NULL")).scalar() or 0
        db.session.commit()
        update_task(task_id, task_name, 100, status_string["end"])
        clear_task_status(task_id)
        registra_importazione("giacenze", esito=True, messaggio="MATRIXWS 1002/1")
        return {"success": True, "message": "Giacenze MATRIXWS importate.", "summary": counters}
    except Exception as exc:
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], exc)
        registra_importazione("giacenze", esito=False, messaggio=str(exc))
        _log_matrixws_import_error("giacenze", exc)
        return {"success": False, "error": str(exc), "summary": counters}


def _compare_keyed_snapshots(file_rows, matrix_rows, *, fields, sample_limit=25):
    file_map = {row["key"]: row for row in file_rows}
    matrix_map = {row["key"]: row for row in matrix_rows}
    missing = sorted(set(file_map) - set(matrix_map), key=str)
    extra = sorted(set(matrix_map) - set(file_map), key=str)
    changed = []
    for key in sorted(set(file_map) & set(matrix_map), key=str):
        differences = {
            field: {"file": file_map[key].get(field), "matrixws": matrix_map[key].get(field)}
            for field in fields
            if file_map[key].get(field) != matrix_map[key].get(field)
        }
        if differences and len(changed) < sample_limit:
            changed.append({"key": key, "differences": differences})
    return {
        "file_count": len(file_map),
        "matrixws_count": len(matrix_map),
        "missing_in_matrixws": len(missing),
        "extra_in_matrixws": len(extra),
        "changed_count": sum(
            1 for key in set(file_map) & set(matrix_map)
            if any(file_map[key].get(field) != matrix_map[key].get(field) for field in fields)
        ),
        "missing_sample": missing[:sample_limit],
        "extra_sample": extra[:sample_limit],
        "changed_sample": changed,
    }


def compare_file_matrixws_sources(task_id=None):
    """Confronta file e MATRIXWS in memoria senza modificare il database operativo."""
    from routes.esportazioni_teamsystem import serve_risorsa
    from tools.redis_utils import clear_task_status, status_string, update_task

    task_name = "Confronto import file e MATRIXWS"
    update_task(task_id, task_name, 0, status_string["start"])
    temp_files = []
    try:
        db.session.rollback()
        source_files = {
            kind: configured_source_file(kind)
            for kind in ("articles", "barcodes", "stock")
        }
        articles_file = serve_risorsa(source_files["articles"])
        barcode_file = serve_risorsa(source_files["barcodes"])
        stock_file = serve_risorsa(source_files["stock"])
        temp_files = [articles_file, barcode_file, stock_file]

        article_file_rows = []
        with open(articles_file, "r", encoding="utf-8", errors="ignore") as handle:
            for index, row in enumerate(csv.reader(handle, delimiter="\t")):
                if index == 0 or len(row) < 4:
                    continue
                code = clean_text(row[0])
                description = clean_text(row[1])
                if not code or not description:
                    continue
                raw_price = (row[3] or "").strip()
                price = Decimal("0") if not raw_price else Decimal(raw_price[:-2] + "." + raw_price[-2:])
                article_file_rows.append({
                    "key": code,
                    "descrizione": description,
                    "descrizione_aggiuntiva": clean_text(row[2]),
                    "prezzo": price,
                })
        article_matrix_rows, _ = _fetch_matrixws_article_rows(renew_secret=False)
        article_matrix_rows = [
            {"key": parsed["cod_art"], "descrizione": parsed["descrizione"],
             "descrizione_aggiuntiva": parsed["descrizione_aggiuntiva"], "prezzo": parsed["prezzo"]}
            for row in article_matrix_rows
            if (parsed := _parse_matrixws_article_row(row)) is not None
        ]

        barcode_file_rows = []
        with open(barcode_file, "r", encoding="utf-8", errors="ignore") as handle:
            for index, row in enumerate(csv.reader(handle, delimiter="\t")):
                if index == 0 or len(row) < 4:
                    continue
                cod_art, cod_bar = clean_text(row[0]).strip(), clean_text(row[3]).strip()
                if cod_art and cod_bar:
                    barcode_file_rows.append({"key": (cod_bar, cod_art), "cod_bar": cod_bar, "cod_art": cod_art})
        barcode_matrix_rows, _ = _fetch_matrixws_service_rows("1006", renew_secret=False)
        barcode_matrix_rows = [
            {"key": (cod_bar, cod_art), "cod_bar": cod_bar, "cod_art": cod_art}
            for row in barcode_matrix_rows
            if (cod_art := _clean_registry_text(row.get("AM-CODMAGFOR2")))
            and (cod_bar := _clean_registry_text(row.get("WKC-BAR-COD|100237|")))
        ]

        with open(stock_file, "r", encoding="utf-8", errors="ignore") as handle:
            stock_file_rows, stock_file_counters = _collect_stock_rows(csv.reader(handle, delimiter="\t"))
        stock_file_rows = [
            {"key": row["cod_art"], **row}
            for row in stock_file_rows
        ]
        stock_matrix_rows, _ = _fetch_matrixws_service_rows("1002", renew_secret=False)
        from tools.matrixws_stock_snapshot import collect_matrixws_stock
        stock_matrix_rows, stock_matrix_counters = collect_matrixws_stock(stock_matrix_rows)
        stock_matrix_rows = [{"key": row["cod_art"], **row} for row in stock_matrix_rows]
        result = {
            "success": True,
            "message": "Confronto completato senza modificare il database.",
            "summary": {
                "articles": _compare_keyed_snapshots(article_file_rows, article_matrix_rows,
                    fields=("descrizione", "descrizione_aggiuntiva", "prezzo")),
                "barcodes": _compare_keyed_snapshots(barcode_file_rows, barcode_matrix_rows,
                    fields=("cod_art",)),
                "stock": _compare_keyed_snapshots(stock_file_rows, stock_matrix_rows,
                    fields=("giac_neg", "giac_www")),
                "stock_file_counters": stock_file_counters,
                "stock_matrix_counters": stock_matrix_counters,
            },
        }
        db.session.rollback()
        update_task(task_id, task_name, 100, status_string["end"])
        clear_task_status(task_id)
        return result
    except Exception as exc:
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], exc)
        logger.exception("Errore nel confronto file/MATRIXWS")
        return {"success": False, "error": str(exc)}
    finally:
        source_basenames = {os.path.basename(path).lower() for path in source_files.values()} if 'source_files' in locals() else set()
        for path in temp_files:
            if path and os.path.exists(path) and os.path.basename(path).lower() not in source_basenames:
                try:
                    os.unlink(path)
                except OSError:
                    logger.warning("Impossibile rimuovere il file temporaneo di confronto: %s", path)


def preview_matrixws_articoli(task_id=None):
    """Verifica l'intero batch articoli MATRIXWS senza scrivere nel database."""
    from tools.redis_utils import clear_task_status, status_string, update_task

    task_name = "Verifica articoli MATRIXWS"
    update_task(task_id, task_name, 0, status_string["start"])
    counters = {
        "source": "matrixws:500004/1",
        "total_rows": 0,
        "valid_rows": 0,
        "new_rows": 0,
        "existing_rows": 0,
        "unchanged_rows": 0,
        "updated_rows": 0,
        "skipped": 0,
        "duplicate_codes": 0,
        "invalid_decimal": 0,
        "secret_renewed": False,
    }
    try:
        rows, secret_renewed = _fetch_matrixws_article_rows()
        counters["secret_renewed"] = secret_renewed
        counters["total_rows"] = len(rows)
        seen = set()
        duplicate_codes = set()
        for index, row in enumerate(rows, 1):
            if index % 250 == 0:
                update_task(task_id, task_name, min(95, int(index / max(len(rows), 1) * 95)), status_string["update"])
            try:
                parsed = _parse_matrixws_article_row(row)
            except ValueError:
                counters["invalid_decimal"] += 1
                counters["skipped"] += 1
                continue
            if parsed is None:
                counters["skipped"] += 1
                continue
            code = parsed["cod_art"]
            if code in seen:
                duplicate_codes.add(code)
                continue
            seen.add(code)
            article = Articoli.query.filter_by(cod_art=code).first()
            if article is None:
                counters["new_rows"] += 1
            else:
                counters["existing_rows"] += 1
                same = (
                    article.descrizione == parsed["descrizione"]
                    and (article.descrizione_aggiuntiva or "") == parsed["descrizione_aggiuntiva"]
                    and _parse_matrixws_article_decimal(article.prezzo) == parsed["prezzo"]
                )
                counters["unchanged_rows" if same else "updated_rows"] += 1
        counters["duplicate_codes"] = len(duplicate_codes)
        counters["valid_rows"] = len(seen)
        counters["fields_ignored"] = [
            "M-UM", "M-CMAGIMP", "M-CMAGPER",
            "M-CSCIM", "M-COMERCIA", "M-COMERCIV", "M-RIC(1)",
            "M-SCIMP(1)", "M-SCONTO1(1)", "M-CSCONTO(1)",
        ]
        db.session.rollback()
        update_task(task_id, task_name, 100, status_string["end"])
        clear_task_status(task_id)
        logger.info("Verifica articoli MATRIXWS completata: %s", counters)
        return {"success": True, "message": "Verifica completata: nessun dato importato.", "summary": counters}
    except Exception as exc:
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], exc)
        logger.exception("Errore nella verifica articoli MATRIXWS")
        return {"success": False, "error": str(exc), "summary": counters}


@log_task(logger)
def import_articoli_matrixws(task_id=None):
    """Importa articoli e campi prezzo dal servizio MATRIXWS 500004/1."""
    from tools.redis_utils import clear_task_status, status_string, update_task
    from models import ImportRun

    task_name = "Importazione articoli MATRIXWS"
    update_task(task_id, task_name, 0, status_string["start"])
    counters = {"source": "matrixws:500004/1", "total_rows": 0, "created": 0,
                "updated": 0, "unchanged": 0, "conflicts": 0, "skipped": 0,
                "duplicate_codes": 0, "invalid_rows": 0,
                "pending_descriptions": 0, "pending_recodings": 0}
    try:
        db.create_all()
        rows, secret_renewed = _fetch_matrixws_article_rows()
        counters["total_rows"] = len(rows)
        parsed_rows = {}
        duplicates = set()
        for row in rows:
            try:
                parsed = _parse_matrixws_article_row(row)
            except ValueError:
                counters["invalid_rows"] += 1
                continue
            if parsed is None:
                counters["skipped"] += 1
                continue
            code = parsed["cod_art"]
            if code in parsed_rows:
                duplicates.add(code)
                continue
            parsed_rows[code] = parsed
        counters["duplicate_codes"] = len(duplicates)
        if duplicates:
            raise MatrixWSError(
                f"Import articoli bloccato: MATRIXWS ha restituito {len(duplicates)} codici duplicati.",
                kind="duplicate_article_codes", details={"codes": sorted(duplicates)[:25]},
            )
        if not parsed_rows:
            raise MatrixWSError("Import articoli bloccato: nessun articolo valido ricevuto.", kind="empty_articles")

        current_count = Articoli.query.count()
        if current_count >= 100 and len(parsed_rows) < int(current_count * 0.80):
            raise MatrixWSError(
                f"Snapshot MATRIXWS anomalo: {len(parsed_rows)} articoli validi contro {current_count} presenti.",
                kind="anomalous_article_snapshot",
            )
        existing = {item.cod_art: item for item in Articoli.query.execution_options(
            include_archived_articles=True
        ).filter(
            Articoli.cod_art.in_(list(parsed_rows))).all()}
        p3_present = any(parsed["has_prezzo_3"] for parsed in parsed_rows.values())
        counters.update({"secret_renewed": secret_renewed, "prezzo_3_returned": p3_present})
        if not p3_present:
            counters["warning"] = "M-PREZZO(3) assente: prezzo legacy preservato; importati gli altri campi disponibili."

        run = ImportRun(task_id=str(task_id or "matrixws"), file_name="MATRIXWS 500004/1")
        db.session.add(run)
        db.session.flush()
        from tools.article_conflict_workflow import ConflictContext, description_key
        conflict_context = ConflictContext()
        # Matching text is only a review candidate, never sufficient for automatic deletion.
        absent_by_description = {}
        source_description_counts = Counter(
            description_key(p["descrizione"],p["descrizione_aggiuntiva"]) for p in parsed_rows.values())
        for previous in Articoli.query.filter(~Articoli.cod_art.in_(list(parsed_rows))).all():
            key = description_key(previous.descrizione,previous.descrizione_aggiuntiva)
            absent_by_description.setdefault(key, []).append(previous)

        for index, (code, parsed) in enumerate(parsed_rows.items(), 1):
            item = existing.get(code)
            created = item is None
            changed = False
            if item is not None and item.archived_at is not None:
                item.archived_at = None
                item.archived_by = None
                item.archive_note = None
                changed = True
            if item is None:
                item = Articoli(cod_art=code, descrizione=parsed["descrizione"],
                                descrizione_aggiuntiva=parsed["descrizione_aggiuntiva"])
                db.session.add(item)
                counters["created"] += 1
            elif ((item.descrizione or "") != parsed["descrizione"]
                  or (item.descrizione_aggiuntiva or "") != parsed["descrizione_aggiuntiva"]):
                incoming = {}
                previous = {}
                for field in ("descrizione", "descrizione_aggiuntiva"):
                    if (getattr(item, field) or "") == parsed[field]:
                        continue
                    rule = _find_conflict_rule("CODICE_RIASSEGNATO_O_DESC_DISCORDANTE", code,
                                               field, parsed[field], getattr(item, field), conflict_context)
                    if rule and rule.action == "KEEP_CSV":
                        setattr(item, field, parsed[field])
                        changed = True
                    elif not rule or rule.action != "KEEP_DB":
                        incoming[field] = parsed[field]
                        previous[field] = getattr(item, field)
                if incoming:
                    counters["pending_descriptions"] += 1
                    _add_import_conflict_once(run, "CODICE_RIASSEGNATO_O_DESC_DISCORDANTE",
                                             {"cod_art": code, "csv": incoming, "db": previous}, counters, conflict_context)

            key = description_key(parsed["descrizione"],parsed["descrizione_aggiuntiva"])
            candidates = absent_by_description.get(key, [])
            if len(candidates) == 1 and source_description_counts[key] == 1:
                separate_rule=conflict_context.rule('RICODIFICA_ARTICOLO',code,'old_code',candidates[0].cod_art,candidates[0].cod_art)
                if separate_rule and separate_rule.action=='KEEP_DB':
                    candidates=[]
            if len(candidates) == 1 and source_description_counts[key] == 1:
                counters["pending_recodings"] += 1
                _add_import_conflict_once(run, "RICODIFICA_ARTICOLO", {
                    "cod_art": code, "old_code": candidates[0].cod_art,
                    "csv": {"descrizione": parsed["descrizione"],
                            "descrizione_aggiuntiva": parsed["descrizione_aggiuntiva"]},
                    "db": {"descrizione": candidates[0].descrizione,
                           "descrizione_aggiuntiva": candidates[0].descrizione_aggiuntiva},
                }, counters, conflict_context)

            for flag, field, value in (
                ("has_prezzo_1", "prezzo_1", parsed["prezzo_1"]),
                ("has_prezzo_3", "prezzo_3", parsed["prezzo_3"]),
                ("has_costo", "costo", parsed["costo"]),
                ("has_aliquota_iva", "aliquota_iva", parsed["aliquota_iva"]),
            ):
                if parsed[flag]:
                    old_value = getattr(item, field)
                    if old_value != value:
                        changed = True
                    setattr(item, field, value)
            if parsed["has_prezzo_3"] and parsed["prezzo_3"] is not None:
                if item.prezzo != parsed["prezzo_3"]:
                    changed = True
                item.prezzo = parsed["prezzo_3"]
            if not created:
                counters["updated" if changed else "unchanged"] += 1
            if index % 250 == 0:
                update_task(task_id, task_name, min(95, int(index / len(parsed_rows) * 95)), status_string["update"])

        run.finished_at = datetime.utcnow()
        run.summary = dict(counters)
        db.session.commit()
        update_task(task_id, task_name, 100, status_string["end"])
        clear_task_status(task_id)
        registra_importazione("articoli", esito=True, messaggio="MATRIXWS 500004/1")
        pending = counters["pending_descriptions"] + counters["pending_recodings"]
        message = "Articoli MATRIXWS importati."
        if pending:
            message += (f" Da verificare nell'utility: {counters['pending_descriptions']} descrizioni, "
                        f"{counters['pending_recodings']} possibili ricodifiche. Prezzi aggiornati indipendentemente.")
        return {"success": True, "partial": bool(pending), "message": message, "summary": counters}
    except Exception as exc:
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], exc)
        registra_importazione("articoli", esito=False, messaggio=str(exc))
        _log_matrixws_import_error("articoli", exc)
        return {"success": False, "error": str(exc), "summary": counters}


def _validate_matrixws_registry_state():
    expected_record_type = {"customer": "1", "supplier": "2"}
    contaminated = []
    registries = BusinessRegistry.query.filter(
        BusinessRegistry.kind.in_(tuple(expected_record_type)),
        BusinessRegistry.source == "teamsystem",
    ).all()
    for registry in registries:
        if not isinstance(registry.source_payload, dict):
            continue
        if registry.source_payload.get("source") != "matrixws":
            continue
        if (
            registry.source_record_type != expected_record_type[registry.kind]
            or registry.source_code != _canonical_matrixws_registry_code(registry.source_code)
        ):
            contaminated.append(registry)

    if contaminated:
        raise MatrixWSError(
            "Import anagrafiche bloccato: sono presenti record della precedente chiamata CLIFOR "
            f"non ancora bonificati ({len(contaminated)}).",
            kind="contaminated_registry",
        )


def _fetch_matrixws_registry_rows():
    payload = {
        "CodiceWS": "500001",
        "Schema": "1",
        "Versione": "20260001",
        "Operazione": "read",
        "Ditta": "1",
        "TabellaCampi": [],
    }
    config = MatrixWSConfig.from_app_config(current_app.config)
    result = call_matrixws_sync(config, payload, method="POST", timeout=(10, 300))
    secret_renewed = False
    if result["status_code"] == 401:
        renewed_secret = renew_matrixws_secret(config)
        _save_renewed_matrixws_secret(renewed_secret)
        config = MatrixWSConfig.from_app_config(current_app.config)
        result = call_matrixws_sync(config, payload, method="POST", timeout=(10, 300))
        secret_renewed = True

    rows = _matrixws_response_rows(result)
    if not rows:
        raise MatrixWSError(
            "MATRIXWS non ha restituito anagrafiche dal servizio 500001/1.",
            kind="empty_response",
        )
    return rows, secret_renewed


def _import_registry_matrixws_rows(
    rows,
    kind,
    *,
    secret_renewed=False,
    task_id=None,
    task_name="Importazione anagrafiche",
    progress_offset=0,
    progress_span=50,
):
    record_type_by_kind = {"customer": "1", "supplier": "2"}
    label_by_kind = {"customer": "clienti", "supplier": "fornitori"}
    plural_key_by_kind = {"customer": "customers", "supplier": "suppliers"}
    expected_record_type = record_type_by_kind.get(kind)
    label = label_by_kind.get(kind)
    plural_key = plural_key_by_kind.get(kind)
    if expected_record_type is None or label is None or plural_key is None:
        raise ValueError(f"Tipo anagrafica MATRIXWS non supportato: {kind}")

    counters = _registry_import_counters()
    counters["total_rows"] = len(rows)
    counters["source"] = "matrixws:500001/1"
    counters["secret_renewed"] = secret_renewed

    record_type_counts = {}
    parsed_by_source_code = {}
    conflicting_source_codes = set()
    for row in rows:
        record_type = _matrixws_value(row, "CF-TIPO|100002|") or ""
        record_type_counts[record_type] = record_type_counts.get(record_type, 0) + 1
        if record_type != expected_record_type:
            continue

        parsed = _parse_matrixws_registry_row(row, kind)
        if parsed:
            previous = parsed_by_source_code.get(parsed["source_code"])
            if previous and (
                previous.get("legal_name") != parsed.get("legal_name")
                or previous.get("vat_number") != parsed.get("vat_number")
                or previous.get("tax_code") != parsed.get("tax_code")
            ):
                conflicting_source_codes.add(parsed["source_code"])
            else:
                parsed_by_source_code[parsed["source_code"]] = parsed
        else:
            counters["skipped"] += 1

    expected_rows = record_type_counts.get(expected_record_type, 0)
    if expected_rows == 0:
        raise MatrixWSError(
            f"Import {label} bloccato: MATRIXWS non ha restituito record CF-TIPO={expected_record_type}.",
            kind=f"missing_{kind}_record_type",
            details={"record_types": record_type_counts},
        )

    if conflicting_source_codes:
        raise MatrixWSError(
            f"Import {label} bloccato: MATRIXWS ha restituito lo stesso codice "
            f"con anagrafiche diverse ({len(conflicting_source_codes)} codici).",
            kind=f"conflicting_{kind}_codes",
            details={"source_codes": sorted(conflicting_source_codes)[:25]},
        )

    parsed_rows = list(parsed_by_source_code.values())
    if not parsed_rows:
        raise MatrixWSError(
            f"Import {label} bloccato: nessun record valido dopo il controllo dei campi obbligatori.",
            kind=f"empty_{kind}_records",
            details={"record_type_rows": expected_rows, "skipped": counters["skipped"]},
        )
    counters["record_types"] = record_type_counts
    counters["filtered_other_record_types"] = len(rows) - expected_rows
    counters[f"filtered_non_{plural_key}"] = counters["filtered_other_record_types"]
    counters[f"unique_{plural_key}"] = len(parsed_rows)

    response_keys = {key for row in rows for key in row}
    required_keys = {
        "CF-TIPO|100002|",
        "CF-PRLIST|100002|",
        "CFCOD",
        "ANRASO|100003|",
        "ANPIVA|100003|",
        "ANCOFI|100003|",
        "ANIND|100003|",
        "ANCAP|100003|",
        "ANCITTA|100003|",
        "ANPROV|100003|",
        "ANTELEFONO|100003|",
        "ANEMAIL|100003|",
        "CF-AREA|100002|",
        "CF-ZONA|100002|",
        "CF-CATE|100002|",
        "CF-SCATE|100002|",
        *{f"CF-STAT{index}|100002|" for index in range(1, 6)},
    }
    counters["missing_required_response_keys"] = sorted(required_keys - response_keys)
    counters["fields_to_add_to_response"] = [
        "descrizione area",
        "descrizione zona",
        "descrizione categoria",
        "descrizione sottocategoria",
        "descrizioni codici statistici 1-5",
        "codice listino cliente (CF-PRLIST|100002|)",
        "cellulare",
        "fax",
        "PEC/email alternativa",
    ]

    logger.info(
        "Import %s MATRIXWS 500001: ricevuti=%s validi=%s scartati=%s campi_tecnici_mancanti=%s",
        label,
        len(rows),
        len(parsed_rows),
        counters["skipped"],
        counters["missing_required_response_keys"],
    )
    _upsert_registry_rows(
        parsed_rows,
        kind,
        counters,
        task_id=task_id,
        task_name=task_name,
        progress_offset=progress_offset,
        progress_span=progress_span,
    )
    logger.info("Import %s MATRIXWS 500001 completato: %s", label, counters)
    return counters


def _import_registry_matrixws_customers(
    task_id=None,
    task_name="Importazione anagrafiche",
    progress_offset=0,
    progress_span=60,
):
    """Wrapper mantenuto per gli eventuali richiami diretti del solo ramo clienti."""
    _validate_matrixws_registry_state()
    rows, secret_renewed = _fetch_matrixws_registry_rows()
    return _import_registry_matrixws_rows(
        rows,
        "customer",
        secret_renewed=secret_renewed,
        task_id=task_id,
        task_name=task_name,
        progress_offset=progress_offset,
        progress_span=progress_span,
    )


@log_task(logger)
def import_anagrafiche(task_id=None):
    from tools.redis_utils import update_task, clear_task_status, status_string

    task_name = "Importazione anagrafiche TeamSystem"
    update_task(task_id, task_name, 0, status_string["start"])
    logger.info(">>> Entrata nella funzione: import_anagrafiche()")

    summary = {}
    try:
        db.create_all()
        _validate_matrixws_registry_state()
        matrixws_rows, secret_renewed = _fetch_matrixws_registry_rows()
        summary["customers"] = _import_registry_matrixws_rows(
            matrixws_rows,
            "customer",
            secret_renewed=secret_renewed,
            task_id=task_id,
            task_name=task_name,
            progress_offset=0,
            progress_span=60,
        )
        db.session.flush()
        summary["suppliers"] = _import_registry_matrixws_rows(
            matrixws_rows,
            "supplier",
            secret_renewed=secret_renewed,
            task_id=task_id,
            task_name=task_name,
            progress_offset=60,
            progress_span=40,
        )
        db.session.commit()
        update_task(task_id, task_name, 100, status_string["end"])
        if task_id:
            clear_task_status(task_id)
        registra_importazione("anagrafiche", esito=True)
        return {"success": True, "message": "Anagrafiche importate con successo", "summary": summary}
    except Exception as e:
        _log_matrixws_import_error("anagrafiche", e)
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], e)
        registra_importazione("anagrafiche", esito=False, messaggio=str(e))
        return {"success": False, "error": str(e), "summary": summary}


@log_task(logger)
def import_estratti_conto_clienti(task_id=None):
    """Importa lo snapshot dei movimenti contabili clienti TeamSystem."""
    from routes.esportazioni_teamsystem import serve_risorsa
    from tools.redis_utils import clear_task_status, status_string, update_task

    task_name = "Importazione estratti conto clienti TeamSystem"
    file_name = configured_source_file("customer_statements")
    trace_path = configured_trace_path("customer_statements")
    update_task(task_id, task_name, 0, status_string["start"])
    logger.info(">>> Import estratti conto clienti: %s tracciato=%s", file_name, trace_path.name if trace_path else None)

    try:
        if trace_path is None or not trace_path.is_file():
            raise ValueError("Nessun tracciato valido configurato per le situazioni contabili")
        file_path = serve_risorsa(file_name)
        with open(file_path, "rb") as source_file:
            source_data = source_file.read()
        if not source_data:
            raise ValueError(f"Il file {file_name} è vuoto")

        source_sha256 = hashlib.sha256(source_data).hexdigest()
        fields = _read_teamsystem_trace(trace_path)
        required = {
            "ECS-CODICE", "ECS-RAGSOC", "ECS-SCADE", "ECS-DATAREG",
            "ECS-NUMDOC", "ECS-DATDOC", "ECS-IMPORTO-EUR",
            "ECS-DESCRIZIONE", "ECS-DESCRIAGG", "ECS-SEGNO",
        }
        missing = sorted(required - fields.keys())
        if missing:
            raise ValueError(f"Campi mancanti nel tracciato: {', '.join(missing)}")

        previous = CustomerAccountStatementImport.query.filter_by(source_sha256=source_sha256).first()
        if previous:
            source_rows = source_data.splitlines()
            existing_entries = {
                entry.row_number: entry
                for entry in CustomerAccountEntry.query.filter_by(import_id=previous.id).all()
            }
            metadata_updated = 0
            if len(source_rows) == previous.record_count and len(existing_entries) == previous.record_count:
                for row_number, row in enumerate(source_rows, start=1):
                    entry = existing_entries[row_number]
                    get_value = lambda name: _teamsystem_text(row, fields[name])
                    accounting_reason = get_value("ECS-CAUSALE") if "ECS-CAUSALE" in fields else None
                    accounting_reference = get_value("ECS-NUMRIF") if "ECS-NUMRIF" in fields else None
                    description = get_value("ECS-DESCRIZIONE")
                    is_balance_relevant = customer_statement_row_is_balance_relevant(
                        accounting_reason, accounting_reference, description,
                    )
                    if (
                        entry.accounting_reason != accounting_reason
                        or entry.accounting_reference != accounting_reference
                        or entry.is_balance_relevant != is_balance_relevant
                    ):
                        entry.accounting_reason = accounting_reason
                        entry.accounting_reference = accounting_reference
                        entry.is_balance_relevant = is_balance_relevant
                        payload = dict(entry.source_payload or {})
                        payload["installment_number"] = (
                            get_value("ECS-NUMRATA") if "ECS-NUMRATA" in fields else None
                        )
                        entry.source_payload = payload
                        metadata_updated += 1
                if metadata_updated:
                    db.session.commit()
            message = (
                f"File già importato il {previous.imported_at:%d/%m/%Y %H:%M}: "
                f"{previous.record_count} movimenti, {previous.customer_count} clienti"
            )
            update_task(task_id, task_name, 100, status_string["end"])
            if task_id:
                clear_task_status(task_id)
            registra_importazione("estratti_conto_clienti", esito=True, messaggio=message)
            logger.info(
                "Snapshot contabile già presente: import_id=%s sha256=%s metadati_aggiornati=%s",
                previous.id, source_sha256, metadata_updated,
            )
            return {
                "success": True,
                "processed": False,
                "import_id": previous.id,
                "metadata_updated": metadata_updated,
                "message": message,
            }

        record_length = max(item["end"] for item in fields.values())
        rows = source_data.splitlines()
        invalid_lengths = [(index, len(row)) for index, row in enumerate(rows, start=1) if len(row) != record_length]
        if not rows:
            raise ValueError(f"Il file {file_name} non contiene record")
        if invalid_lengths:
            index, length = invalid_lengths[0]
            raise ValueError(f"Record {index} lungo {length} caratteri invece dei {record_length} previsti")

        registries_by_code = {}
        for registry in BusinessRegistry.query.filter_by(kind="customer").all():
            try:
                normalized_code = str(int(registry.source_code))
            except (TypeError, ValueError):
                continue
            registries_by_code.setdefault(normalized_code, registry)

        statement_import = CustomerAccountStatementImport(
            source_file=file_name,
            trace_file=trace_path.name,
            source_sha256=source_sha256,
        )
        db.session.add(statement_import)
        db.session.flush()

        customer_codes = set()
        matched_codes = set()
        unmatched_codes = set()
        for index, row in enumerate(rows, start=1):
            get_value = lambda name: _teamsystem_text(row, fields[name])
            source_code = get_value("ECS-CODICE")
            normalized_code = str(int(source_code)) if source_code.isdigit() else source_code.lstrip("0") or "0"
            registry = registries_by_code.get(normalized_code)
            customer_codes.add(source_code)
            (matched_codes if registry else unmatched_codes).add(source_code)

            side = get_value("ECS-SEGNO").upper()
            if side not in {"D", "A"}:
                raise ValueError(f"Segno contabile non valido al record {index}: {side or '(vuoto)'}")
            amount = abs(_teamsystem_decimal(get_value("ECS-IMPORTO-EUR")))
            accounting_reason = get_value("ECS-CAUSALE") if "ECS-CAUSALE" in fields else None
            accounting_reference = get_value("ECS-NUMRIF") if "ECS-NUMRIF" in fields else None
            description = get_value("ECS-DESCRIZIONE")
            is_balance_relevant = customer_statement_row_is_balance_relevant(
                accounting_reason, accounting_reference, description,
            )
            db.session.add(CustomerAccountEntry(
                import_id=statement_import.id,
                row_number=index,
                registry_id=registry.id if registry else None,
                source_customer_code=source_code,
                customer_name=get_value("ECS-RAGSOC") or (registry.display_name if registry else source_code),
                registration_date=_teamsystem_date(get_value("ECS-DATAREG")),
                document_date=_teamsystem_date(get_value("ECS-DATDOC")),
                due_date=_teamsystem_date(get_value("ECS-SCADE")),
                document_number=get_value("ECS-NUMDOC"),
                description=description,
                additional_description=get_value("ECS-DESCRIAGG"),
                accounting_reason=accounting_reason,
                accounting_reference=accounting_reference,
                is_balance_relevant=is_balance_relevant,
                accounting_side=side,
                amount=amount,
                signed_amount=amount if side == "D" else -amount,
                source_payload={
                    "record_type": get_value("ECS-TIPO") if "ECS-TIPO" in fields else None,
                    "document_number_suffix": get_value("ECS-NUMDOC-BIS") if "ECS-NUMDOC-BIS" in fields else None,
                    "installment_number": get_value("ECS-NUMRATA") if "ECS-NUMRATA" in fields else None,
                },
            ))
            if index % 200 == 0:
                update_task(task_id, task_name, min(90, int(index / len(rows) * 90)), status_string["start"])

        statement_import.record_count = len(rows)
        statement_import.customer_count = len(customer_codes)
        statement_import.matched_customer_count = len(matched_codes)
        statement_import.unmatched_customer_count = len(unmatched_codes)
        db.session.commit()

        message = (
            f"Importati {len(rows)} movimenti di {len(customer_codes)} clienti; "
            f"{len(matched_codes)} collegati, {len(unmatched_codes)} non collegati"
        )
        update_task(task_id, task_name, 100, status_string["end"])
        if task_id:
            clear_task_status(task_id)
        registra_importazione("estratti_conto_clienti", esito=True, messaggio=message)
        logger.info(
            "Snapshot contabile importato: import_id=%s record=%s clienti=%s collegati=%s non_collegati=%s sha256=%s",
            statement_import.id, len(rows), len(customer_codes), len(matched_codes), len(unmatched_codes), source_sha256,
        )
        return {
            "success": True,
            "processed": True,
            "import_id": statement_import.id,
            "file_name": file_name,
            "record_count": len(rows),
            "customer_count": len(customer_codes),
            "matched_customer_count": len(matched_codes),
            "unmatched_customer_count": len(unmatched_codes),
            "message": message,
        }
    except Exception as e:
        logger.exception("Errore durante l'importazione degli estratti conto clienti:")
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], e)
        registra_importazione("estratti_conto_clienti", esito=False, messaggio=str(e))
        return {
            "success": False,
            "processed": False,
            "file_name": file_name,
            "error": str(e),
        }


@log_task(logger)
def import_ps(task_id=None):
    from tools.redis_utils import update_task, status_string

    task_name = "Importazione dati da Prestashop"
    update_task(task_id, task_name, 0, status_string['start'])
    logger.info(">>> Entrata nella funzione: import_ps()")
    logger.info("Importazione Prestashop avviata...")
    counters = {
        "created": 0,
        "existing": 0,
        "images": 0,
        "skipped": 0,
        "total_rows": 0,
    }

    try:
        product_ids = get_product_ids()
        total_rows = len(product_ids)
        counters["total_rows"] = total_rows

        if total_rows == 0:
            update_task(task_id, task_name, 100, status_string['end'])
            registra_importazione("prestashop", esito=True)
            return {
                "success": True,
                "message": "Nessun prodotto Prestashop da importare",
                "progress": 100,
                "summary": counters,
            }

        for index, product_id in enumerate(product_ids):
            prodotto = get_product_payload(product_id)
            if not prodotto:
                counters["skipped"] += 1
                if index % 10 == 0:
                    progresso = int(((index + 1) / total_rows) * 100)
                    update_task(task_id, task_name, progresso, status_string['update'])
                continue

            cod_art = prodotto['cod_art']
            pid = prodotto['id']
            platform_link = ProductPlatformLink.query.filter_by(cod_art=cod_art, platform="prestashop").first()
            if not platform_link:
                platform_link = ProductPlatformLink(cod_art=cod_art, platform="prestashop")
                db.session.add(platform_link)
            platform_link.external_id = str(pid)
            platform_link.external_url = prodotto.get("external_url")
            platform_link.status = "present"
            platform_link.last_sync_at = datetime.utcnow()
            platform_link.last_error = None
            platform_link.raw_payload = prodotto.get("raw_payload")

            existing_articolo = Articoli.query.filter_by(cod_art=cod_art).first()
            if not existing_articolo:
                nuovo_articolo = Articoli(
                    cod_art=cod_art,
                    descrizione=prodotto['name'],
                    prezzo=float(prodotto['price'])
                )
                db.session.add(nuovo_articolo)
                db.session.flush()
                platform_link.id_art = nuovo_articolo.id_art
                counters["created"] += 1
                logger.info(f"Articolo {cod_art} inserito.")
            else:
                counters["existing"] += 1
                platform_link.id_art = existing_articolo.id_art
                logger.info(f"Articolo {cod_art} già presente, salto inserimento.")

            p_images = get_product_images(pid, cod_art)
            prodotto['images'] = p_images
            counters["images"] += len(p_images)

            if index % 10 == 0:
                progresso = int(((index + 1) / total_rows) * 100)
                update_task(task_id, task_name, progresso, status_string['update'])

            logger.info(f"Prodotto {cod_art} importato: {prodotto['name']} con {len(p_images)} immagini.")

        db.session.commit()
        update_task(task_id, task_name, 100, status_string['end'])
        registra_importazione("prestashop", esito=True)
        return {
            "success": True,
            "message": "Dati Prestashop importati con successo",
            "progress": 100,
            "summary": counters,
        }

    except Exception as e:
        logger.exception("Errore durante l'importazione Prestashop")
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string['error'], e)
        registra_importazione("prestashop", esito=False, messaggio=str(e))
        return {"success": False, "error": str(e), "summary": counters}


@log_task(logger)
def import_poleepo_products(task_id=None, options=None):
    from tools.redis_utils import update_task, status_string
    from tools.shipping_connectors import PoleepoConnector, ShippingConnectorError, ShippingConnectorNotConfigured

    options = options or {}
    task_name = "Importazione prodotti da Poleepo"
    update_task(task_id, task_name, 0, status_string["start"])

    counters = {
        "created": 0,
        "existing": 0,
        "links": 0,
        "fields": 0,
        "assets": 0,
        "skipped": 0,
        "errors": 0,
        "total_rows": 0,
    }

    try:
        integration = CourierIntegration.query.filter_by(code="poleepo").first()
        if not integration:
            integration = CourierIntegration(code="poleepo", name="Poleepo", is_enabled=True)
            db.session.add(integration)
            db.session.flush()

        connector = PoleepoConnector(integration=integration)
        remote_products = connector.import_products(
            page_size=options.get("page_size", 100),
            max_pages=options.get("max_pages", 50),
        )
        counters["total_rows"] = len(remote_products)

        if not remote_products:
            registra_importazione("poleepo_prodotti", esito=True, messaggio="Nessun prodotto Poleepo da importare")
            update_task(task_id, task_name, 100, status_string["end"])
            return {"success": True, "message": "Nessun prodotto Poleepo da importare", "summary": counters}

        for index, raw_product in enumerate(remote_products, start=1):
            try:
                prodotto = _normalize_poleepo_product(raw_product)
                cod_art = prodotto["cod_art"]
                external_id = prodotto["external_id"]
                if not cod_art:
                    counters["skipped"] += 1
                    continue

                articolo = Articoli.query.filter_by(cod_art=cod_art).first()
                if not articolo:
                    articolo = Articoli(
                        cod_art=cod_art,
                        descrizione=prodotto["name"] or cod_art,
                        prezzo=_decimal_or_zero(prodotto["price"]),
                    )
                    db.session.add(articolo)
                    db.session.flush()
                    counters["created"] += 1
                else:
                    counters["existing"] += 1

                link = ProductPlatformLink.query.filter_by(cod_art=cod_art, platform="poleepo").first()
                if not link:
                    link = ProductPlatformLink(cod_art=cod_art, platform="poleepo")
                    db.session.add(link)
                    counters["links"] += 1
                link.id_art = articolo.id_art
                link.external_id = external_id or None
                link.external_url = prodotto["external_url"]
                link.status = "present"
                link.last_sync_at = datetime.utcnow()
                link.last_error = None
                link.raw_payload = prodotto["raw_payload"]

                if prodotto["description"]:
                    _upsert_platform_field(cod_art, "poleepo", "description", prodotto["description"], external_id)
                    counters["fields"] += 1
                if prodotto["short_description"]:
                    _upsert_platform_field(cod_art, "poleepo", "description_short", prodotto["short_description"], external_id)
                    counters["fields"] += 1

                for image_index, image in enumerate(prodotto["images"]):
                    if _upsert_remote_asset(cod_art, "poleepo", image, image_index):
                        counters["assets"] += 1

            except Exception as item_exc:
                counters["errors"] += 1
                logger.exception("Errore import prodotto Poleepo: %s", item_exc)

            if task_id and (index == 1 or index % 10 == 0 or index == len(remote_products)):
                progress = int((index / max(len(remote_products), 1)) * 100)
                update_task(task_id, task_name, progress, status_string["update"])

            if index % 50 == 0:
                db.session.commit()

        integration.last_sync_at = datetime.utcnow()
        integration.is_enabled = True
        db.session.commit()
        registra_importazione("poleepo_prodotti", esito=True, messaggio=str(counters))
        update_task(task_id, task_name, 100, status_string["end"])
        return {"success": True, "message": "Prodotti Poleepo importati", "summary": counters}

    except (ShippingConnectorNotConfigured, ShippingConnectorError) as e:
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string["error"], e)
        registra_importazione("poleepo_prodotti", esito=False, messaggio=str(e))
        return {"success": False, "error": str(e), "summary": counters}
    except Exception as e:
        db.session.rollback()
        logger.exception("Errore durante l'importazione prodotti Poleepo")
        update_task(task_id, task_name, 0, status_string["error"], e)
        registra_importazione("poleepo_prodotti", esito=False, messaggio=str(e))
        return {"success": False, "error": str(e), "summary": counters}


@log_task(logger)
def import_articoli(task_id=None):
    from datetime import datetime
    from routes.esportazioni_teamsystem import serve_risorsa
    from tools.redis_utils import (
        clear_task_status,
        get_import_source_signature,
        set_import_source_signature,
        status_string,
        update_task,
    )
    from models import ImportRun, ImportConflict  # se l'import nel tuo progetto è diverso, adegua

    task_name = "Importazione articoli"
    update_task(task_id, task_name, 0, status_string['start'])
    logger.info(">>> Entrata nella funzione: import_articoli()")
    logger.info("Importazione articoli avviata...")

    run = None
    file_csv = None
    cleanup_download = False
    counters = {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
        "conflicts": 0,
        "skipped": 0,
        "total_rows": 0,
    }

    try:
        db.create_all()
        source_file = configured_source_file("articles")
        file_csv = serve_risorsa(source_file)
        cleanup_download = os.path.basename(file_csv).lower() != os.path.basename(source_file).lower()
        source_stat = os.stat(file_csv)
        source_signature = f"{source_stat.st_size}:{source_stat.st_mtime_ns}"
        logger.info("File articoli: %s (%d byte, modificato %s)", file_csv, source_stat.st_size,
                    datetime.fromtimestamp(source_stat.st_mtime).isoformat(timespec="seconds"))
        if get_import_source_signature("articles") == source_signature:
            clear_task_status(task_id)
            logger.info("Import articoli saltato: archivio sorgente invariato")
            return {
                "success": True,
                "skipped": True,
                "reason": "unchanged_source",
                "message": "Archivio articoli invariato.",
            }

        # Crea ImportRun
        run = ImportRun(
            task_id=str(task_id) if task_id else "manual",
            file_name=source_file,
            started_at=datetime.utcnow(),
        )
        db.session.add(run)
        db.session.flush()  # ottieni run.id

        with open(file_csv, 'r', encoding='utf-8', errors='ignore') as csvfile:
            reader = list(csv.reader(csvfile, delimiter='\t'))
            total_rows = len(reader)
            counters["total_rows"] = max(total_rows - 1, 0)
            logger.info(f"Righe totali: {total_rows}")

            if total_rows <= 1:
                raise Exception("Il file CSV non contiene dati validi")

            with db.session.no_autoflush:
                for index, row in enumerate(reader):
                    if index == 0:
                        continue  # header

                    if len(row) < 4:
                        counters["skipped"] += 1
                        continue

                    cod_art = clean_text(row[0])
                    descrizione = clean_text(row[1])
                    descrizione_aggiuntiva = clean_text(row[2])
                    prezzo = float(row[3][:-2] + "." + row[3][-2:]) if row[3].strip() else 0.0

                    if not cod_art or not descrizione:
                        counters["skipped"] += 1
                        continue

                    # 1) lookup per codice
                    articolo_by_code = Articoli.query.filter_by(cod_art=cod_art).first()

                    # 2) lookup per identità descrittiva (descrizione + descrizione_aggiuntiva)
                    articolo_by_desc = Articoli.query.filter_by(
                        descrizione=descrizione,
                        descrizione_aggiuntiva=descrizione_aggiuntiva
                    ).first()

                    if articolo_by_code is None:
                        # 1) cod_art nuovo
                        if articolo_by_desc is None:
                            # 1. cod_art nuovo e descr+agg non esistono -> insert sicuro
                            nuovo_articolo = Articoli(
                                cod_art=cod_art,
                                descrizione=descrizione,
                                descrizione_aggiuntiva=descrizione_aggiuntiva,
                                prezzo=prezzo,
                                prezzo_3=prezzo,
                            )
                            db.session.add(nuovo_articolo)
                            counters["created"] += 1
                        else:
                            # 1a) cod_art nuovo ma descr+agg esistono -> conflitto
                            _add_import_conflict_once(
                                run,
                                "DESCRIZIONE_DIVERGENTE",
                                {
                                    "cod_art_csv": cod_art,
                                    "descrizione_csv": descrizione,
                                    "descrizione_aggiuntiva_csv": descrizione_aggiuntiva,
                                    "prezzo_csv": prezzo,
                                    "match_db": {
                                        "cod_art": articolo_by_desc.cod_art,
                                        "descrizione": articolo_by_desc.descrizione,
                                        "descrizione_aggiuntiva": articolo_by_desc.descrizione_aggiuntiva,
                                        "prezzo": float(articolo_by_desc.prezzo) if articolo_by_desc.prezzo is not None else None,
                                    }
                                },
                                counters,
                            )

                    else:
                        # cod_art esiste: controlla che identità descrittiva combaci
                        same_desc = (articolo_by_code.descrizione == descrizione)
                        same_desc_add = (articolo_by_code.descrizione_aggiuntiva == descrizione_aggiuntiva)

                        if not (same_desc and same_desc_add):
                            # codice esistente ma descrizione discordante -> risoluzione automatica o conflitto
                            conflict_payload = {
                                "cod_art": cod_art,
                                "csv": {
                                    "descrizione": descrizione,
                                    "descrizione_aggiuntiva": descrizione_aggiuntiva,
                                    "prezzo": prezzo,
                                },
                                "db": {
                                    "descrizione": articolo_by_code.descrizione,
                                    "descrizione_aggiuntiva": articolo_by_code.descrizione_aggiuntiva,
                                    "prezzo": float(articolo_by_code.prezzo) if articolo_by_code.prezzo is not None else None,
                                }
                            }
                            if not _apply_import_conflict_resolution_if_available(
                                "CODICE_RIASSEGNATO_O_DESC_DISCORDANTE",
                                cod_art,
                                conflict_payload["csv"],
                                conflict_payload["db"],
                                articolo_by_code,
                                counters,
                            ):
                                _add_import_conflict_once(
                                    run,
                                    "CODICE_RIASSEGNATO_O_DESC_DISCORDANTE",
                                    conflict_payload,
                                    counters,
                                )
                        else:
                            # identità combacia -> update prezzo se diverso
                            prezzo_db = float(articolo_by_code.prezzo) if articolo_by_code.prezzo is not None else 0.0
                            if prezzo_db != prezzo:
                                articolo_by_code.prezzo = prezzo
                                articolo_by_code.prezzo_3 = prezzo
                                counters["updated"] += 1
                            else:
                                counters["unchanged"] += 1

                    # progresso
                    if index % 50 == 0:
                        progresso = int((index / total_rows) * 100)
                        update_task(task_id, task_name, progresso, status_string['update'])

        # chiudi run
        run.finished_at = datetime.utcnow()
        counters.update({
            "source_size": source_stat.st_size,
            "source_modified_at": datetime.fromtimestamp(source_stat.st_mtime).isoformat(timespec="seconds"),
        })
        run.summary = counters

        db.session.commit()
        set_import_source_signature("articles", source_signature)
        update_task(task_id, task_name, 100, status_string['end'])
        logger.info("Articoli importati con successo!")
        logger.info(f"Summary import articoli: {counters}")

        if task_id:
            clear_task_status(task_id)
        registra_importazione("articoli", esito=True)
        return {'message': 'Articoli importati con successo!', 'progress': 100, 'summary': counters}

    except Exception as e:
        logger.exception("Errore durante l'importazione degli Articoli:")
        db.session.rollback()

        try:
            # prova a registrare esito sul run se esiste
            if run is not None:
                run.finished_at = datetime.utcnow()
                run.summary = {**counters, "error": str(e)}
                db.session.add(run)
                db.session.commit()
        except Exception:
            db.session.rollback()

        update_task(task_id, task_name, 0, status_string['error'], e)
        registra_importazione("articoli", esito=False, messaggio=str(e))
        return {'success': False, 'error': str(e)}
    finally:
        if cleanup_download and file_csv:
            try:
                os.unlink(file_csv)
            except OSError:
                logger.warning("Impossibile rimuovere il file temporaneo articoli: %s", file_csv)



@log_task(logger)
def import_giacenze(task_id=None):
    from routes.esportazioni_teamsystem import serve_risorsa
    from tools.redis_utils import (
        clear_task_status,
        get_import_source_signature,
        set_import_source_signature,
        status_string,
        update_task,
    )
    task_name = "Importazione giacenze da gestionale"
    update_task(task_id, task_name, 0, status_string['start'])
    logger.info(">>> Entrata nella funzione: import_giacenze()")
    logger.info("Importazione giacenze avviata...")
    file_csv = None
    cleanup_download = False
    try:
        db.create_all()
        source_file = configured_source_file("stock")
        file_csv = serve_risorsa(source_file)
        cleanup_download = os.path.basename(file_csv).lower() != os.path.basename(source_file).lower()
        source_stat = os.stat(file_csv)
        source_modified_at = datetime.fromtimestamp(source_stat.st_mtime)
        source_signature = f"{source_stat.st_size}:{source_stat.st_mtime_ns}"
        logger.info("File giacenze: %s (%d byte, modificato %s)", file_csv, source_stat.st_size,
                    source_modified_at.isoformat(timespec="seconds"))
        if get_import_source_signature("stock") == source_signature:
            clear_task_status(task_id)
            logger.info("Import giacenze saltato: archivio sorgente invariato")
            return {
                "success": True,
                "skipped": True,
                "reason": "unchanged_source",
                "message": "Archivio giacenze invariato.",
            }
        with open(file_csv, 'r', encoding='utf-8', errors='ignore') as csvfile:
            stock_rows, counters = _collect_stock_rows(
                csv.reader(csvfile, delimiter='\t'),
                lambda progress: update_task(task_id, task_name, progress, status_string['update']),
            )
        source_stat_after = os.stat(file_csv)
        if (
            source_stat_after.st_size != source_stat.st_size
            or source_stat_after.st_mtime_ns != source_stat.st_mtime_ns
        ):
            raise RuntimeError("Archivio giacenze modificato durante la lettura; import rinviato")
        logger.info("Righe giacenze lette: %d", counters["total_rows"])
        if counters["total_rows"] == 0:
            raise ValueError("Il file giacenze non contiene righe dati")
        if not stock_rows:
            raise ValueError("Il file giacenze non contiene quantità valide per i depositi 0/400")
        counters.update({
            "source_file": source_file,
            "source_size": source_stat.st_size,
            "source_modified_at": source_modified_at.isoformat(timespec="seconds"),
        })

        update_task(task_id, task_name, 85, status_string['update'])
        existing_rows = db.session.query(
            Giacenza.cod_art, Giacenza.giac_neg, Giacenza.giac_www
        ).all()
        if len(existing_rows) >= 100 and len(stock_rows) < int(len(existing_rows) * 0.80):
            raise RuntimeError(
                f"Snapshot giacenze anomalo: {len(stock_rows)} articoli contro {len(existing_rows)} correnti"
            )
        created_rows, changed_rows, removed_codes, unchanged_count = _diff_stock_rows(stock_rows, existing_rows)
        counters.update({
            "created": len(created_rows),
            "updated": len(changed_rows),
            "removed": len(removed_codes),
            "unchanged": unchanged_count,
        })

        if created_rows:
            db.session.execute(Giacenza.__table__.insert(), created_rows)
        if changed_rows:
            db.session.bulk_update_mappings(Giacenza, changed_rows)
        for offset in range(0, len(removed_codes), 500):
            Giacenza.query.filter(
                Giacenza.cod_art.in_(removed_codes[offset:offset + 500])
            ).delete(synchronize_session=False)
        if created_rows:
            db.session.execute(db.text("""
                UPDATE giacenza AS g
                SET id_art = a.id_art
                FROM articoli AS a
                WHERE a.cod_art = g.cod_art AND g.id_art IS NULL
            """))
        counters["missing_articles"] = db.session.execute(db.text(
            "SELECT COUNT(*) FROM giacenza WHERE id_art IS NULL"
        )).scalar() or 0
        db.session.commit()
        set_import_source_signature("stock", source_signature)
        update_task(task_id, task_name, 100, status_string['end'])
        logger.info("Giacenze importate con successo: %s", counters)
        if task_id:
            clear_task_status(task_id)
        changed_count = counters["created"] + counters["updated"] + counters["removed"]
        if changed_count == 0:
            return {
                'success': True,
                'skipped': True,
                'reason': 'no_changes',
                'message': 'Nessuna giacenza variata.',
                'progress': 100,
                'summary': counters,
            }
        history_message = (
            f"{source_file}; +{counters['created']} ~{counters['updated']} -{counters['removed']}; "
            f"NEG {counters['total_giac_neg']}; WWW {counters['total_giac_www']}; "
            f"sorgente {source_modified_at.strftime('%d/%m/%Y %H:%M')}"
        )
        registra_importazione("giacenze", esito=True, messaggio=history_message)
        return {
            'success': True,
            'message': 'Giacenze importate con successo!',
            'progress': 100,
            'summary': counters,
        }
    except Exception as e:
        logger.exception("Errore durante l'importazione delle Giacenze:")
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string['error'], e)
        registra_importazione("giacenze", esito=False, messaggio=str(e))
        return {'success': False, 'error': str(e)}
    finally:
        if cleanup_download and file_csv:
            try:
                os.unlink(file_csv)
            except OSError:
                logger.warning("Impossibile rimuovere il file temporaneo giacenze: %s", file_csv)


@log_task(logger)
def import_barcode(task_id=None):
    result = run_import_barcode(task_id)
    status_code = 200 if result.get("success", True) else 500
    return jsonify(result), status_code


def run_import_barcode(task_id=None):
    from routes.esportazioni_teamsystem import serve_risorsa
    from tools.redis_utils import update_task, clear_task_status, status_string
    task_name = "Importazione codici a barre articoli da gestionale"
    update_task(task_id, task_name, 0, status_string['start'])
    logger.info(">>> Entrata nella funzione: run_import_barcode()")
    logger.info("Importazione codici a barre avviata...")
    db.create_all()
    counters = {
        "inserted": 0,
        "duplicates": 0,
        "missing_article": 0,
        "skipped": 0,
        "total_rows": 0,
    }
    try:
        file_csv = serve_risorsa(configured_source_file("barcodes"))
        logger.info(f"File CSV: {file_csv}")
        with open(file_csv, 'r', encoding='utf-8', errors='ignore') as csvfile:
            reader = list(csv.reader(csvfile, delimiter='\t'))
            total_rows = len(reader)
            counters["total_rows"] = max(total_rows - 1, 0)
            logger.info(f"Righe totali: {total_rows}")

            barcode_rows = []
            seen_keys = set()

            with db.session.no_autoflush:
                for index, row in enumerate(reader):
                    if index > 0 and len(row) >= 4:
                        cod_bar = clean_text(row[3]).strip()
                        cod_art = clean_text(row[0]).strip()
                        if cod_bar and cod_art:
                            unique_key = (cod_bar, cod_art)
                            if unique_key in seen_keys:
                                counters["duplicates"] += 1
                                continue
                            seen_keys.add(unique_key)
                            barcode_rows.append({
                                "cod_bar": cod_bar,
                                "cod_art": cod_art,
                            })
                        else:
                            counters["skipped"] += 1
                    elif index > 0:
                        counters["skipped"] += 1
                    # 🔁 Aggiorna progresso ogni 50 righe
                    if index % 500 == 0:
                        progresso = int((index / max(total_rows, 1)) * 80)
                        update_task(task_id, task_name, progresso, status_string['update'])
        db.session.query(Barcode).delete()
        logger.info("Tabella codici a barre svuotata.")
        if barcode_rows:
            db.session.execute(Barcode.__table__.insert(), barcode_rows)
            db.session.execute(db.text("""
                UPDATE barcode
                SET id_art = articoli.id_art
                FROM articoli
                WHERE barcode.cod_art = articoli.cod_art
            """))
            counters["missing_article"] = db.session.execute(db.text("""
                SELECT COUNT(*)
                FROM barcode
                WHERE id_art IS NULL
            """)).scalar() or 0
        counters["inserted"] = len(barcode_rows)
        db.session.commit()
        logger.info("Codici a Barre importati con successo!")
        logger.info("Summary import barcode: %s", counters)
        update_task(task_id, task_name, 100, status_string['end'])
        if task_id:
            clear_task_status(task_id)
        registra_importazione("barcode", esito=True)
        return {
            'success': True,
            'message': 'Codici a Barre importati con successo!',
            'progress': 100,
            'summary': counters,
        }
    except Exception as e:
        logger.exception("Errore durante l'importazione dei codici a barre:")
        db.session.rollback()
        update_task(task_id, task_name, 0, status_string['error'], e)
        registra_importazione("barcode", esito=False, messaggio=str(e))
        return {'success': False, 'error': str(e)}


def registra_importazione(modulo, esito=True, messaggio=None):
    if messaggio is not None:
        messaggio = str(messaggio)
        if len(messaggio) > 255:
            messaggio = messaggio[:252] + "..."
    try:
        db.session.rollback()
    except Exception:
        db.session.remove()
    try:
        nuova_import = Importazione(
            modulo=modulo,
            timestamp=datetime.now(),
            esito=esito,
            messaggio=messaggio
        )
        db.session.add(nuova_import)
        db.session.commit()
    except Exception:
        logger.exception("Errore durante la registrazione dello storico importazioni")
        db.session.rollback()
