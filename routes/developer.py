from datetime import datetime

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import and_, func, or_

from extensions import db
from models import AppVisitor, Role, User, UserRole
from tools.role_required import role_required
from tools.log_utils import get_logger


developer_bp = Blueprint("developer", __name__)
logger = get_logger("developer")


@developer_bp.get('/prezzi-rapidi')
@login_required
@role_required('dev', configurable=False)
def quick_prices():
    from tools.quick_prices import render_quick_prices
    return render_quick_prices(trial=True)


@developer_bp.get('/prezzi-rapidi/dati')
@login_required
@role_required('dev', configurable=False)
def quick_prices_data():
    from tools.quick_prices import quick_prices_response
    return quick_prices_response()


@developer_bp.get("/responsive")
@login_required
@role_required("dev")
def responsive():
    logger.info("Apertura diagnostica responsive sulla Home")
    return current_app.view_functions["home"]()


def _active_user_role_condition(now):
    return or_(
        UserRole.type == "lifetime",
        and_(
            UserRole.type == "until",
            or_(UserRole.valid_until.is_(None), UserRole.valid_until >= now),
        ),
        and_(
            UserRole.type == "period",
            UserRole.valid_from <= now,
            or_(UserRole.valid_until.is_(None), UserRole.valid_until >= now),
        ),
    )


@developer_bp.get("/dashboard")
@login_required
@role_required("dev")
def dashboard():
    now = datetime.now()
    active_condition = _active_user_role_condition(now)
    role_counts = (
        db.session.query(
            Role.name,
            Role.description,
            Role.weight,
            func.count(func.distinct(UserRole.user_id)).label("user_count"),
        )
        .outerjoin(UserRole, and_(UserRole.role_id == Role.id, active_condition))
        .group_by(Role.id, Role.name, Role.description, Role.weight)
        .order_by(Role.weight.desc(), Role.name.asc())
        .all()
    )
    active_user_ids = db.session.query(UserRole.user_id).filter(active_condition)
    users_without_active_role = User.query.filter(~User.id.in_(active_user_ids)).count()

    return render_template(
        "developer/dashboard.html",
        unique_visitors=AppVisitor.query.count(),
        total_visits=db.session.query(func.coalesce(func.sum(AppVisitor.visit_count), 0)).scalar(),
        total_users=User.query.count(),
        users_without_active_role=users_without_active_role,
        role_counts=role_counts,
    )


def _article_cleanup_json(data, status=200):
    response = jsonify(data)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


@developer_bp.get("/utility/articoli-non-gestionale")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_page():
    response = current_app.make_response(render_template("developer/article_reconciliation.html"))
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return response


@developer_bp.post("/utility/articoli-non-gestionale/scans")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_scan():
    from tools.article_reconciliation import ReconciliationError, scan_matrix_articles
    from tools.matrixws_client import MatrixWSError
    try:
        return _article_cleanup_json({"ok": True, **scan_matrix_articles(current_user.id)})
    except ReconciliationError as exc:
        db.session.rollback()
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 409)
    except MatrixWSError as exc:
        db.session.rollback()
        logger.warning("Verifica articoli MatrixWS non riuscita: %s", exc.log_diagnostics())
        return _article_cleanup_json({"ok": False, "error": "MatrixWS non ha restituito uno snapshot verificabile."}, 502)
    except Exception:
        db.session.rollback()
        logger.exception("Errore nella scansione articoli mancanti dal gestionale")
        return _article_cleanup_json({"ok": False, "error": "Scansione non riuscita. Nessun articolo è stato modificato."}, 500)


@developer_bp.get("/utility/articoli-non-gestionale/scans/<int:run_id>")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_candidates(run_id):
    from tools.article_reconciliation import ReconciliationError, candidates
    try:
        data = candidates(run_id, page=request.args.get("page", 1, type=int) or 1,
                          search=request.args.get("q", ""))
        return _article_cleanup_json(data)
    except ReconciliationError as exc:
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 404)


@developer_bp.get("/utility/articoli-non-gestionale/scans/<int:run_id>/targets")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_targets(run_id):
    from tools.article_reconciliation import ReconciliationError, target_articles
    try:
        return _article_cleanup_json({"ok": True, "articles": target_articles(run_id, request.args.get("q", ""))})
    except ReconciliationError as exc:
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 409)


@developer_bp.get("/utility/articoli-non-gestionale/scans/<int:run_id>/articles/<code>/impact")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_delete_impact(run_id, code):
    from tools.article_reconciliation import ReconciliationError, delete_impact, get_run
    try:
        get_run(run_id, require_fresh=True)
        return _article_cleanup_json({"ok": True, "impact": delete_impact(code)})
    except ReconciliationError as exc:
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 409)


@developer_bp.post("/utility/articoli-non-gestionale/scans/<int:run_id>/articles/<code>/archive")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_archive(run_id, code):
    from tools.article_reconciliation import ReconciliationError, archive_article
    try:
        return _article_cleanup_json(archive_article(run_id, code, current_user.id))
    except ReconciliationError as exc:
        db.session.rollback()
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 409)
    except Exception:
        db.session.rollback()
        logger.exception("Archiviazione articolo non riuscita")
        return _article_cleanup_json({"ok": False, "error": "Archiviazione non riuscita."}, 500)


@developer_bp.post("/utility/articoli-non-gestionale/scans/<int:run_id>/articles/<code>/merge")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_merge(run_id, code):
    from tools.article_reconciliation import ReconciliationError, merge_missing_article
    data = request.get_json(silent=True) or {}
    target_code = str(data.get("target_code") or "").strip()
    if not target_code:
        return _article_cleanup_json({"ok": False, "error": "Seleziona l'articolo nuovo nel gestionale."}, 400)
    try:
        return _article_cleanup_json(merge_missing_article(run_id, code, target_code, current_user.id))
    except (ReconciliationError, ValueError) as exc:
        db.session.rollback()
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 409)
    except Exception:
        db.session.rollback()
        logger.exception("Fusione articolo mancante non riuscita")
        return _article_cleanup_json({"ok": False, "error": "Fusione non riuscita; nessuna modifica è stata confermata."}, 500)


@developer_bp.post("/utility/articoli-non-gestionale/scans/<int:run_id>/articles/<code>/delete")
@login_required
@role_required("dev", configurable=False)
def article_reconciliation_delete(run_id, code):
    from tools.article_reconciliation import ReconciliationError, permanently_delete_article
    try:
        return _article_cleanup_json(permanently_delete_article(run_id, code, current_user.id))
    except ReconciliationError as exc:
        db.session.rollback()
        return _article_cleanup_json({"ok": False, "error": str(exc)}, 409)
    except Exception:
        db.session.rollback()
        logger.exception("Cancellazione definitiva articolo non riuscita")
        return _article_cleanup_json({"ok": False, "error": "Cancellazione non riuscita; nessuna modifica è stata confermata."}, 500)
