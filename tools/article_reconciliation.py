"""Compare app articles with the live MatrixWS master and apply explicit cleanup."""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import MetaData, Table, and_, delete, func, inspect, or_, select, update

from extensions import db
from models import Articoli, ArticleMaintenanceAction, ArticleReconciliationRun
from tools.article_conflicts import merge_articles

SNAPSHOT_MAX_AGE = timedelta(minutes=30)
PAGE_SIZE = 100


class ReconciliationError(ValueError):
    pass


def _article_rows(include_archived=False):
    query = Articoli.query
    if include_archived:
        query = query.execution_options(include_archived_articles=True)
    return query.order_by(Articoli.cod_art).all()


def scan_matrix_articles(user_id):
    """Fetch and validate a full MatrixWS article snapshot before comparing."""
    from tools.importazioni import _fetch_matrixws_article_rows, _parse_matrixws_article_row

    db.session.rollback()
    raw_rows, _secret_renewed = _fetch_matrixws_article_rows(renew_secret=False)
    parsed = {}
    duplicates = set()
    invalid = 0
    skipped = 0
    for row in raw_rows:
        try:
            article = _parse_matrixws_article_row(row)
        except ValueError:
            invalid += 1
            continue
        if article is None:
            skipped += 1
            continue
        code = article["cod_art"]
        if code in parsed:
            duplicates.add(code)
        parsed[code] = article

    active_count = Articoli.query.count()
    if not parsed:
        raise ReconciliationError("MatrixWS non ha restituito articoli validi: verifica interrotta.")
    if duplicates:
        raise ReconciliationError(f"Snapshot non sicuro: {len(duplicates)} codici duplicati nel gestionale.")
    if invalid:
        raise ReconciliationError(f"Snapshot non sicuro: {invalid} righe con dati non validi.")
    if active_count >= 100 and len(parsed) < int(active_count * 0.80):
        raise ReconciliationError(
            f"Snapshot incompleto: {len(parsed)} articoli validi contro {active_count} attivi nell'app."
        )

    codes = sorted(parsed)
    articles = _article_rows()
    missing_count = sum(1 for article in articles if article.cod_art not in parsed)
    run = ArticleReconciliationRun(
        source_hash=hashlib.sha256("\n".join(codes).encode("utf-8")).hexdigest(),
        source_codes=codes,
        source_count=len(codes),
        article_count=len(articles),
        missing_count=missing_count,
        created_by=user_id,
    )
    db.session.add(run)
    db.session.commit()
    return {
        "run_id": run.id,
        "source_count": run.source_count,
        "article_count": run.article_count,
        "missing_count": run.missing_count,
        "skipped_rows": skipped,
        "created_at": run.created_at.isoformat(),
        "source_hash": run.source_hash,
    }


def get_run(run_id, *, require_fresh=False):
    run = db.session.get(ArticleReconciliationRun, run_id)
    if run is None:
        raise ReconciliationError("Scansione non trovata. Esegui una nuova verifica.")
    if require_fresh:
        created_at = run.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - created_at > SNAPSHOT_MAX_AGE:
            raise ReconciliationError("La scansione è scaduta. Aggiorna i dati MatrixWS prima dell'azione.")
    return run


def _source_codes(run):
    return set(run.source_codes or [])


def _is_missing(run, code):
    if code in _source_codes(run):
        raise ReconciliationError("L'articolo risulta ancora presente in MatrixWS. Aggiorna la scansione.")
    article = Articoli.query.filter_by(cod_art=code).with_for_update().first()
    if article is None:
        raise ReconciliationError("Articolo non più attivo o non trovato.")
    return article


def candidates(run_id, *, page=1, search=""):
    run = get_run(run_id)
    source = _source_codes(run)
    articles = [a for a in _article_rows() if a.cod_art not in source]
    query = (search or "").strip().casefold()
    if query:
        articles = [a for a in articles if query in " ".join((a.cod_art, a.descrizione or "", a.descrizione_aggiuntiva or "")).casefold()]
    total = len(articles)
    start = (max(1, int(page)) - 1) * PAGE_SIZE
    page_rows = articles[start:start + PAGE_SIZE]
    archived_count = Articoli.query.execution_options(include_archived_articles=True).filter(
        Articoli.archived_at.is_not(None)
    ).count()
    return {
        "ok": True,
        "run": {"id": run.id, "source_count": run.source_count,
                "article_count": run.article_count, "missing_count": run.missing_count,
                "created_at": run.created_at.isoformat(), "source_hash": run.source_hash},
        "missing_count_current": total,
        "archived_count": archived_count,
        "page": max(1, int(page)), "page_size": PAGE_SIZE,
        "articles": [dict(code=a.cod_art, description=a.descrizione or "",
                           additional=a.descrizione_aggiuntiva or "") for a in page_rows],
    }


def target_articles(run_id, search):
    run = get_run(run_id, require_fresh=True)
    source = _source_codes(run)
    needle = (search or "").strip()
    if len(needle) < 2:
        return []
    pattern = f"%{needle}%"
    rows = Articoli.query.filter(
        Articoli.cod_art.in_(source),
        or_(Articoli.cod_art.ilike(pattern), Articoli.descrizione.ilike(pattern),
            Articoli.descrizione_aggiuntiva.ilike(pattern))
    ).order_by(Articoli.descrizione, Articoli.cod_art).limit(20).all()
    return [dict(code=a.cod_art, description=a.descrizione or "", additional=a.descrizione_aggiuntiva or "")
            for a in rows]


def _record_action(run, code, action, user_id, *, target=None, details=None):
    row = ArticleMaintenanceAction(run_id=run.id, cod_art=code, target_code=target,
                                   action=action, performed_by=user_id, details=details or {})
    db.session.add(row)
    return row


def archive_article(run_id, code, user_id):
    run = get_run(run_id, require_fresh=True)
    article = _is_missing(run, code)
    article.archived_at = datetime.now(timezone.utc)
    article.archived_by = user_id
    article.archive_note = f"Assente in MatrixWS nella scansione {run.id}"
    _record_action(run, code, "archive", user_id, details={"source_hash": run.source_hash})
    db.session.commit()
    return {"ok": True, "action": "archive", "code": code}


def merge_missing_article(run_id, code, target_code, user_id):
    run = get_run(run_id, require_fresh=True)
    if target_code not in _source_codes(run):
        raise ReconciliationError("Il nuovo codice scelto non compare nello snapshot MatrixWS.")
    _is_missing(run, code)
    target = Articoli.query.filter_by(cod_art=target_code).with_for_update().first()
    if target is None:
        raise ReconciliationError("L'articolo di destinazione non è attivo nell'app.")
    moved = merge_articles(code, target_code)
    _record_action(run, code, "merge", user_id, target=target_code,
                   details={"source_hash": run.source_hash, "references": moved})
    db.session.commit()
    return {"ok": True, "action": "merge", "code": code, "target_code": target_code,
            "references": moved}


def delete_impact(code):
    article = Articoli.query.execution_options(include_archived_articles=True).filter_by(cod_art=code).first()
    if article is None:
        raise ReconciliationError("Articolo non trovato.")
    connection = db.session.connection()
    inspector = inspect(connection)
    metadata = MetaData()
    references = []
    blockers = []
    seen = set()
    seen_columns = set()
    for table_name in inspector.get_table_names():
        if table_name in {"articoli", "article_maintenance_actions"}:
            continue
        for fk in inspector.get_foreign_keys(table_name):
            if fk.get("referred_table") != "articoli":
                continue
            columns = fk.get("constrained_columns") or []
            targets = fk.get("referred_columns") or []
            if len(columns) != 1 or len(targets) != 1:
                if not columns or len(columns) != len(targets):
                    blockers.append({"table": table_name, "reason": "Riferimento composto non ispezionabile"})
                    continue
                table = Table(table_name, metadata, autoload_with=connection, resolve_fks=False)
                conditions = [
                    table.c[column] == getattr(article, target)
                    for column, target in zip(columns, targets)
                ]
                count = connection.execute(select(func.count()).select_from(table).where(
                    and_(*conditions)
                )).scalar_one()
                if count:
                    blockers.append({"table": table_name, "count": count,
                                     "reason": "Riferimento composto non gestito automaticamente"})
                    references.append({"table": table_name, "column": ", ".join(columns),
                                       "count": count, "disposition": "blocked"})
                continue
            column_name, target_name = columns[0], targets[0]
            signature = (table_name, column_name, target_name, fk.get("name"))
            if signature in seen:
                continue
            seen.add(signature)
            seen_columns.add((table_name, column_name))
            table = Table(table_name, metadata, autoload_with=connection, resolve_fks=False)
            count = connection.execute(select(func.count()).select_from(table).where(
                table.c[column_name] == getattr(article, target_name)
            )).scalar_one()
            if not count:
                continue
            ondelete = (fk.get("options") or {}).get("ondelete")
            if table_name == "product_label_articles" and column_name == "article_code":
                disposition = "delete_link"
            elif str(ondelete or "").upper() == "CASCADE":
                disposition = "cascade"
            elif str(ondelete or "").upper() == "SET NULL" or table.c[column_name].nullable:
                disposition = "unlink"
            else:
                disposition = "blocked"
                blockers.append({"table": table_name, "column": column_name,
                                 "count": count, "reason": "Vincolo non nullable senza azione sicura"})
            references.append({"table": table_name, "column": column_name,
                               "count": count, "disposition": disposition})
    # Some older tables keep article codes/IDs without a declared FK. Never
    # silently leave those references dangling during a permanent deletion.
    for table_name in inspector.get_table_names():
        if table_name in {"articoli", "article_maintenance_actions"}:
            continue
        table = None
        for column_name in ("cod_art", "article_code", "articolo_id", "article_id"):
            if (table_name, column_name) in seen_columns:
                continue
            if table is None:
                table = Table(table_name, metadata, autoload_with=connection, resolve_fks=False)
            if column_name not in table.c:
                continue
            column = table.c[column_name]
            try:
                python_type = column.type.python_type
            except (AttributeError, NotImplementedError):
                python_type = None
            if python_type is int and column_name == "article_id":
                value = article.id_art
            elif python_type is not None and issubclass(python_type, int):
                continue
            else:
                value = code
            count = connection.execute(select(func.count()).select_from(table).where(
                column == value
            )).scalar_one()
            if count:
                blockers.append({"table": table_name, "column": column_name, "count": count,
                                 "reason": "Riferimento articolo legacy senza chiave esterna"})
                references.append({"table": table_name, "column": column_name,
                                   "count": count, "disposition": "blocked"})
    return {"code": code, "references": references, "blockers": blockers,
            "cascade_rows": sum(r["count"] for r in references if r["disposition"] == "cascade"),
            "unlink_rows": sum(r["count"] for r in references if r["disposition"] == "unlink"),
            "link_rows": sum(r["count"] for r in references if r["disposition"] == "delete_link")}


def permanently_delete_article(run_id, code, user_id):
    run = get_run(run_id, require_fresh=True)
    article = _is_missing(run, code)
    impact = delete_impact(code)
    if impact["blockers"]:
        tables = ", ".join(sorted({entry["table"] for entry in impact["blockers"]}))
        raise ReconciliationError("Cancellazione bloccata da riferimenti storici non nullable: " + tables)

    connection = db.session.connection()
    metadata = MetaData()
    inspector = inspect(connection)
    for table_name in inspector.get_table_names():
        if table_name == "articoli":
            continue
        for fk in inspector.get_foreign_keys(table_name):
            if fk.get("referred_table") != "articoli" or len(fk.get("constrained_columns") or []) != 1:
                continue
            column_name = fk["constrained_columns"][0]
            target_name = fk["referred_columns"][0]
            table = Table(table_name, metadata, autoload_with=connection, resolve_fks=False)
            match = table.c[column_name] == getattr(article, target_name)
            if table_name == "product_label_articles" and column_name == "article_code":
                connection.execute(table.delete().where(match))
            elif str((fk.get("options") or {}).get("ondelete") or "").upper() not in {"CASCADE", "SET NULL"} and table.c[column_name].nullable:
                connection.execute(update(table).where(match).values({column_name: None}))

    details = {"source_hash": run.source_hash, "reference_impact": impact}
    _record_action(run, code, "delete", user_id, details=details)
    db.session.execute(delete(Articoli.__table__).where(Articoli.cod_art == code))
    db.session.commit()
    return {"ok": True, "action": "delete", "code": code, "impact": impact}
