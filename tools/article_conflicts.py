"""Compatibility and transactional reconciliation for article import conflicts."""
from sqlalchemy import MetaData, Table, and_, delete, func, inspect, select, update

from extensions import db
from models import Articoli, ImportConflictResolution, ProductLabelArticle


def normalize_article_conflict(payload):
    payload = dict(payload or {})
    if payload.get("cod_art_csv") and payload.get("match_db"):
        old = payload["match_db"]
        payload.update(
            cod_art=payload["cod_art_csv"], old_code=old.get("cod_art"),
            csv={field: payload.get(field + "_csv") for field in
                 ("descrizione", "descrizione_aggiuntiva")},
            db={field: old.get(field) for field in
                ("descrizione", "descrizione_aggiuntiva")},
        )
    # Historical price snapshots must never overwrite current ERP prices.
    for side in ("csv", "db"):
        if isinstance(payload.get(side), dict):
            payload[side] = {k: v for k, v in payload[side].items() if k != "prezzo"}
    return payload


def merge_articles(old_code, new_code):
    """Move references, preserving the destination's current ERP values. Caller commits."""
    if not old_code or not new_code or old_code == new_code:
        raise ValueError("La fusione richiede due codici distinti.")
    articles = {a.cod_art: a for a in Articoli.query.filter(
        Articoli.cod_art.in_([old_code, new_code])).order_by(Articoli.cod_art).with_for_update()}
    old, new = articles.get(old_code), articles.get(new_code)
    if old is None or new is None or old.id_art is None or new.id_art is None:
        raise ValueError("Entrambe le anagrafiche devono esistere con un identificativo valido.")
    # MERGE is an explicit user decision in the conflict UI. Keep the current
    # destination (new code) descriptions and move references from the old code;
    # different descriptions are the reason this conflict was raised, not a
    # reason to make the explicit merge action impossible.
    for field in ("ppc", "cpp"):
        before, after = getattr(old, field), getattr(new, field)
        if before not in (None, 1) and before != after:
            if after not in (None, 1):
                raise ValueError("Configurazioni di confezionamento diverse: " + field)
            setattr(new, field, before)

    old_label = db.session.get(ProductLabelArticle, old_code)
    new_label = db.session.get(ProductLabelArticle, new_code)
    if old_label and new_label:
        if old_label.label_id != new_label.label_id:
            raise ValueError("I due articoli hanno etichette diverse: riconciliarle prima della fusione.")
        db.session.delete(old_label)
        db.session.flush()

    # Inspect the actual database, including references added by later migrations.
    connection = db.session.connection()
    inspector = inspect(connection)
    metadata = MetaData()
    moved = {}
    for name in inspector.get_table_names():
        if name in {"articoli", "article_maintenance_actions"}:
            continue
        replacements = {}
        for fk in inspector.get_foreign_keys(name):
            if fk.get("referred_table") != "articoli":
                continue
            if len(fk["constrained_columns"]) != 1:
                columns = fk.get("constrained_columns") or []
                targets = fk.get("referred_columns") or []
                if not columns or len(columns) != len(targets):
                    raise ValueError("Riferimento composto non ispezionabile: " + name)
                table = Table(name, metadata, autoload_with=connection, resolve_fks=False)
                conditions = [table.c[column] == getattr(old, target)
                              for column, target in zip(columns, targets)]
                references = connection.execute(select(func.count()).select_from(table).where(
                    and_(*conditions)
                )).scalar_one()
                if references:
                    raise ValueError("Riferimento composto non supportato: " + name)
                continue
            target = fk["referred_columns"][0]
            if target in {"cod_art", "id_art"}:
                replacements[fk["constrained_columns"][0]] = (
                    getattr(old, target), getattr(new, target))
        if name in {"import_inventario", "rettifiche_inventario"}:
            replacements["articolo_id"] = (old_code, new_code)
        table = Table(name, metadata, autoload_with=connection, resolve_fks=False)
        # A few legacy tables store article references by convention without a
        # declared FK. Repoint only clearly named columns with compatible types.
        for column_name in ("cod_art", "article_code", "articolo_id", "article_id"):
            if column_name not in table.c or column_name in replacements:
                continue
            try:
                python_type = table.c[column_name].type.python_type
            except (AttributeError, NotImplementedError):
                continue
            if python_type is str:
                replacements[column_name] = (old_code, new_code)
            elif python_type is int and column_name == "article_id":
                replacements[column_name] = (old.id_art, new.id_art)
        if not replacements:
            continue
        for column, (before, after) in replacements.items():
            result = connection.execute(update(table).where(table.c[column] == before).values({column: after}))
            moved[name + "." + column] = result.rowcount
    ImportConflictResolution.query.filter_by(entity_key=old_code).update(
        {"entity_key": new_code}, synchronize_session=False)
    # SQL avoids ORM backrefs setting historical references to NULL on deletion.
    db.session.execute(delete(Articoli.__table__).where(Articoli.cod_art == old_code))
    db.session.flush()  # Unique/FK collisions abort the whole transaction; never discard rows.
    db.session.expire_all()
    return moved
