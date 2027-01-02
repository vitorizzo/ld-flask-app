import csv
import json
import logging

import chardet as chardet
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from flask_wtf.csrf import generate_csrf
from psycopg2 import IntegrityError
from sqlalchemy import and_, case, desc, func, or_
from tools.inventory_quantity import parse_quantity
from tools.article_barcodes import barcode_family_filter

from forms.forms import InventarioForm
from extensions import db
from models import Inventario, InventarioRiga, Articoli, Barcode, User, InventarioRigaVersione, ImportInventari, \
    RettificaInventario
from datetime import date, datetime

from tools.log_utils import get_logger

logger = get_logger("inventario", level=logging.DEBUG)

inventario_bp = Blueprint('inventario', __name__)


@inventario_bp.route("/get_csrf_token")
@login_required
def get_csrf_token():
    return jsonify({'csrf_token': generate_csrf()})


@inventario_bp.route("/nuovo", methods=["POST"])
@login_required
def nuovo_inventario():
    oggi = date.today()
    esistente = Inventario.query.filter_by(data_inventario=oggi).filter_by(deposito=dep).first()

    if esistente:
        return jsonify({
            "success": True,
            "id": esistente.id,
            "data": esistente.data_inventario.strftime("%d-%m-%Y"),
            "export_inventario": esistente.export_inventario,
            "fix_movements": esistente.fix_movements,
            "deposito": esistente.deposito,
            "gia_esiste": True
        })

    nuovo = Inventario(data_inventario=oggi)
    db.session.add(nuovo)
    db.session.commit()

    return jsonify({
        "success": True,
        "id": nuovo.id,
        "data": nuovo.data_inventario.strftime("%d-%m-%Y"),
        "export_inventario": False,
        "fix_movements": False,
        "deposito": nuovo.deposito,
        "gia_esiste": False
    })


@inventario_bp.get("/articoli")
@login_required
def cerca_articoli():
    term = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    if not term or len(term) > 160:
        return jsonify(items=[], more=False, barcode=False)
    family, exact = barcode_family_filter(term)
    association = or_(Barcode.id_art == Articoli.id_art,
                      and_(Barcode.id_art.is_(None), Barcode.cod_art == Articoli.cod_art))
    matching_codes = db.session.query(Articoli.cod_art).join(Barcode, association).filter(
        Barcode.cod_bar.startswith(term, autoescape=True))
    condition = family if exact else or_(
        Articoli.cod_art.icontains(term, autoescape=True),
        Articoli.descrizione.icontains(term, autoescape=True),
        Articoli.descrizione_aggiuntiva.icontains(term, autoescape=True),
        Articoli.cod_art.in_(matching_codes))
    rows = Articoli.query.filter(condition).order_by(
        case((func.lower(Articoli.cod_art) == term.lower(), 0), else_=1),
        Articoli.descrizione, Articoli.cod_art
    ).offset((page - 1) * 20).limit(21).all()
    codes = {}
    if rows and not exact:
        pairs = db.session.query(Articoli.cod_art, Barcode.cod_bar).join(Barcode, association).filter(
            Articoli.cod_art.in_([r.cod_art for r in rows[:20]])).order_by(Barcode.cod_bar)
        for code, barcode in pairs:
            if barcode and (code not in codes or barcode.startswith(term)):
                codes[code] = barcode
    return jsonify(items=[dict(code=r.cod_art, name=r.descrizione or "",
                               detail=r.descrizione_aggiuntiva or "", cpp=r.cpp or 1, ppc=r.ppc or 1,
                               barcode=term if exact else codes.get(r.cod_art, ""))
                          for r in rows[:20]], more=len(rows) > 20, barcode=exact)


@inventario_bp.route('/inventario', methods=['GET', 'POST'])
@login_required
def inventario():
    logger.info(f"📥 Route /inventario chiamata: {request.method}")
    today = date.today().isoformat()  # 👈 restituisce 'YYYY-MM-DD'
    form = InventarioForm()
    selected_inventario_id = request.args.get("inv_id", type=int)
    logger.info(f"request.form = {request.form}")
    logger.info(f"form.data = {form.data}")

    if request.method == "POST":
        logger.info(f"🔧 Richiesta POST ricevuta")
        logger.info(f"📦 Dati ricevuti: {request.form}")

        if form.validate():
            logger.info("✅ Form valido!")
            inventario = db.session.get(Inventario, request.form.get("inventario_id_attivo", type=int))
            cod_art = form.cod_art.data
            articolo = Articoli.query.filter_by(cod_art=cod_art).first()
            if not inventario or inventario.data_inventario != form.data_inventario.data or inventario.deposito != form.deposito.data:
                return jsonify(success=False, field="inventario_id_attivo", message="Seleziona di nuovo l’inventario."), 400
            if not articolo:
                return jsonify(success=False, field="cod_art", message="Seleziona un articolo valido."), 400
            if not form.quantita_inserita.data:
                return jsonify(success=False, field="quantita_inserita", message="Inserisci la quantità."), 400
            dep = inventario.deposito
            try:
                nuovo_ppc = int(form.hidden_ppc.data or 1)
                if not 1 <= nuovo_ppc <= 2147483647:
                    raise ValueError
            except ValueError:
                return jsonify(success=False, field="hidden_ppc", message="Correggi i pezzi per collo."), 400
            try:
                nuovo_cpp = int(form.hidden_cpp.data or 1)
                if not 1 <= nuovo_cpp <= 2147483647:
                    raise ValueError
            except ValueError:
                return jsonify(success=False, field="hidden_cpp", message="Correggi i colli per pedana."), 400

            if "formula_quantita" in request.form:
                try:
                    conteggio = parse_quantity(request.form["formula_quantita"], nuovo_cpp, nuovo_ppc)
                except ValueError as exc:
                    return jsonify(success=False, field="formula_quantita", message=str(exc)), 400
            else:
                # Compatibilità con le pagine aperte prima dell'aggiornamento.
                conteggio = dict(quantita_inserita=form.quantita_inserita.data,
                                 num_pedane=form.num_pedane.data, num_cartoni=form.num_cartoni.data,
                                 num_pezzi_sciolti=form.num_pezzi_sciolti.data, cpp=nuovo_cpp, ppc=nuovo_ppc)

            # Salva riga inventario
            riga = InventarioRiga(
                inventario_id=inventario.id,
                articolo_id=cod_art,
                id_art=articolo.id_art,
                descrizione_articolo=articolo.descrizione,
                barcode_articolo=form.barcode_articolo.data,
                **conteggio,
                deposito=dep,
                utente_id=current_user.id,
                timestamp=datetime.now(),
                has_versions=False  # Inizialmente non ha versioni
            )
            db.session.add(riga)
            db.session.flush()  # così riga.id è già disponibile senza commit
            rigaversioni = InventarioRigaVersione(
                riga_id=riga.id,
                deposito=dep,
                **conteggio,
                utente_id=current_user.id,
                timestamp=datetime.now(),
            )
            db.session.add(rigaversioni)
            db.session.commit()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"success": True, "message": "Record aggiunto correttamente!"})
            else:
                flash("Conteggio inventario inserito con successo!", "success")
                return jsonify({"success": False, "message": "Problemi nell'inserimento: Record non aggiunto!"}), 400
                # return redirect(url_for('inventario.inventario', inv_id=inventario.id))
        else:
            logger.warning("❌ Form NON valido")
            logger.warning(form.errors)
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({
                    "success": False,
                    "message": "Problemi nell'inserimento: Record non aggiunto!",
                    "form_errors": form.errors
                }), 400
            else:
                #flash("Errore nei dati inseriti", "danger")
                return jsonify({
                    "success": False,
                    "message": "Problemi nell'inserimento: Record non aggiunto!",
                    "form_errors": form.errors
                }), 400
    inventari = Inventario.query.order_by(Inventario.data_inventario.desc()).all()
    return render_template('inventario.html', form=form, inventari=inventari,
                           selected_inventario_id=selected_inventario_id, today=today)


@inventario_bp.route("/get_dati_inv", methods=["POST"])
@login_required
def get_dati_inventario():
    inv_id = request.json.get("inv_id")
    if not inv_id:
        return jsonify({"success": False, "error": "ID inventario mancante"}), 400

    inventario = Inventario.query.get(inv_id)
    if not inventario:
        return jsonify({"success": False, "error": "Inventario non trovato"}), 404

    dati = {
        "id": inventario.id,
        "data_inventario": inventario.data_inventario.strftime("%Y-%m-%d"),
        "deposito": inventario.deposito,
        "export_inventario": inventario.export_inventario,
        "fix_movements": inventario.fix_movements
    }
    return jsonify({"success": True, "inventario": dati})


@inventario_bp.route("/crea", methods=["POST"])
@login_required
def crea_inventario_con_data():
    data = request.json.get("data_inventario")
    dep = request.json.get("deposito", "000")
    try:
        data_obj = datetime.strptime(data, "%Y-%m-%d").date()
    except Exception:
        return jsonify(success=False, error="Data non valida"), 400

    esistente = Inventario.query.filter_by(data_inventario=data_obj).filter_by(deposito=dep).first()
    if esistente:
        return jsonify({
            "success": True,
            "id": esistente.id,
            "data": esistente.data_inventario.strftime("%d-%m-%Y"),
            "deposito": esistente.deposito,
            "export_inventario": esistente.export_inventario,
            "fix_movements": esistente.fix_movements,
            "gia_esiste": True
        })

    nuovo = Inventario(data_inventario=data_obj, deposito=dep)
    db.session.add(nuovo)
    db.session.commit()

    return jsonify({
        "success": True,
        "id": nuovo.id,
        "data": nuovo.data_inventario.strftime("%d-%m-%Y"),
        "deposito": nuovo.deposito,
        "export_inventario": False,
        "fix_movements": False,
        "gia_esiste": False
    })


@inventario_bp.route('/ultimi_inseriti/<int:inventario_id>')
@login_required
def ultimi_inseriti(inventario_id):
    righe = (
        InventarioRiga.query
        .filter_by(inventario_id=inventario_id, utente_id=current_user.id)
        .order_by(desc(InventarioRiga.timestamp))  # ⬅️ ordina decrescente per timestamp
        .limit(10)
        .all()
    )

    risultati = []
    for r in righe:
        risultati.append({
            "id": r.id,
            "cod_art": r.articolo_id,
            "descrizione": articolo_by_idMov(r.id).json["descrizione"],
            "quantita": r.quantita_inserita
        })

    return jsonify({"success": True, "righe": risultati})


@inventario_bp.route("/righe", methods=["POST"])
@login_required
def righe_inventario():
    data = request.get_json(force=True)  # ✅ evita problemi con content-type

    filtro_descrizione = (data.get("desc_filter") or "").strip()
    filtro_codice = (data.get("cod_filter") or "").strip()
    inventario_id = data.get("inventario_id")

    # ✅ sicurezza: converti a int SOLO se esiste
    try:
        inventario_id = int(inventario_id)
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "inventario_id mancante o non valido"}), 400
    filtro_utente = data.get("user_filter")
    if filtro_utente not in (None, ""):
        try:
            filtro_utente = int(str(filtro_utente))
        except ValueError:
            return jsonify({"success": False, "error": "Utente non valido"}), 400

    # Mantieni tutte le opzioni anche quando i filtri escludono ogni riga.
    utenti = (
        db.session.query(InventarioRiga.utente_id, User.name, User.surname)
        .select_from(InventarioRiga)
        .outerjoin(User, User.id == InventarioRiga.utente_id)
        .filter(InventarioRiga.inventario_id == inventario_id, InventarioRiga.utente_id.isnot(None))
        .distinct()
        .order_by(User.surname, User.name, InventarioRiga.utente_id)
        .all()
    )
    query = (
        db.session.query(InventarioRiga, Articoli.descrizione, Articoli.descrizione_aggiuntiva, User.name, User.surname)
        .select_from(InventarioRiga)
        .outerjoin(User, User.id == InventarioRiga.utente_id)
        .join(Articoli, InventarioRiga.articolo_id == Articoli.cod_art)
        .filter(InventarioRiga.inventario_id == inventario_id)
    )
    if filtro_descrizione:
        query = query.filter(
            or_(
                InventarioRiga.descrizione_articolo.ilike(f"%{filtro_descrizione}%"),
                Articoli.descrizione_aggiuntiva.ilike(f"%{filtro_descrizione}%")
            )
        )
    if filtro_codice:
        query = query.filter(InventarioRiga.articolo_id.ilike(f"%{filtro_codice}%"))
    if filtro_utente not in (None, ""):
        query = query.filter(InventarioRiga.utente_id == filtro_utente)
    righe = query.order_by(InventarioRiga.timestamp.desc(), InventarioRiga.id.desc()).all()

    risultato = []
    for r, name, detail, first, last in righe:
        hv = ""
        if r.has_versions:
            hv = "*"
        risultato.append({
            "id": r.id,
            "cod_art": r.articolo_id,
            "descrizione": " ".join(filter(None, (name, detail))),
            "username": " ".join(filter(None, (first, last))),
            "data_ora": r.timestamp.strftime("%d/%m/%Y %H:%M:%S") if r.timestamp else "",
            "quantita": r.quantita_inserita,
            "utente_id": r.utente_id,
            "barcode": r.barcode_articolo,
            "has_versions": hv
        })

    return jsonify({
        "success": True,
        "righe": risultato,
        "utenti": [{"id": uid, "nome": " ".join(filter(None, (first, last)))}
                   for uid, first, last in utenti],
    })


@inventario_bp.route("/versioni/<riga_id>")
@login_required
def versioni_riga(riga_id):
    righe = InventarioRigaVersione.query.filter_by(riga_id=riga_id).all()
    logger.debug(f"Righe versioni trovate: {righe}")
    movimento_orig = InventarioRiga.query.filter_by(id=riga_id).first()
    risultato = []
    for r in righe:
        logger.debug(f"Riga versione: {r}")
        risultato.append({
            "articolo": movimento_orig.descrizione_articolo,
            "riga_id": riga_id,
            "utente_id": r.utente_id,
            "quantita_inserita": r.quantita_inserita,
            "formula_quantita": r.formula_quantita,
            "timestamp": r.timestamp,
            "num_pedane": r.num_pedane,
            "num_cartoni": r.num_cartoni,
            "num_pezzi_sciolti": r.num_pezzi_sciolti,
            "ppc": r.ppc,
            "cpp": r.cpp
        })

    return jsonify({"success": True, "righe": risultato})


@inventario_bp.route("/username_by_id/<int:user_id>")
@login_required
def username_by_id(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"success": False, "error": "Utente non trovato"}), 404

    username = f"{user.name} {user.surname}"
    return jsonify({"success": True, "username": username})


@inventario_bp.route("/articolo_by_idMov/<int:id_mov>")
@login_required
def articolo_by_idMov(id_mov):
    mov = InventarioRiga.query.filter_by(id=id_mov).first()
    if not mov:
        return jsonify({"success": False, "error": "Movimento non trovato"}), 404
    cod_art = mov.articolo_id
    dati_articolo = Articoli.query.filter_by(cod_art=cod_art).first()
    if not dati_articolo:
        articolo=""
    else:
        articolo = f"{dati_articolo.descrizione} {dati_articolo.descrizione_aggiuntiva}"
    return jsonify({"success": True, "descrizione": articolo})


@inventario_bp.route("/check_import_esistente", methods=["POST"])
def check_import_esistente():
    """
    Controlla se esistono già dati importati per l'inventario richiesto.
    """
    logger.info("📥 Route /check_import_esistente chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"exists": False, "message": "ID inventario mancante"}), 400

    existing = exists_import(inventario_id)

    return jsonify({"exists": existing, "message": "Esiste" if existing else "Non esiste"})


@inventario_bp.route("/check_fix_esistente", methods=["POST"])
def check_fix_esistente():
    """
    Controlla se esistono già movimenti di rettifica per l'inventario richiesto.
    """
    logger.info("📥 Route /check_fix_esistente chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"exists": False, "message": "ID inventario mancante"}), 400

    existing = exists_fix(inventario_id)

    return jsonify({"exists": existing, "message": "Esiste" if existing else "Non esiste"})


def exists_import(inventario_id):
    logger.info("📥 Funzione exist_import chiamata")
    existing = ImportInventari.query.filter_by(inventario_id=inventario_id).first()
    return bool(existing)


def exists_fix(inventario_id):
    logger.info("📥 Funzione exist_fix chiamata")
    existing = RettificaInventario.query.filter_by(inventario_id=inventario_id).first()
    return bool(existing)


@inventario_bp.route("/rettifica", methods=["POST"])
def rettifica_inventario():
    from sqlalchemy import func
    from sqlalchemy.orm import aliased

    logger.info("📥 Route /rettifica chiamata")

    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    check_fix_esistente = exists_fix(inventario_id)
    if check_fix_esistente:
        return jsonify({"success": False, "message": "Rettifiche già eseguite per questo inventario"}), 400

    try:
        R = aliased(InventarioRiga)

        # 1️⃣ Query principale: articoli presenti in ImportInventari
        # outerjoin per avere anche quelli senza movimenti rilevati
        result = (
            db.session.query(
                ImportInventari.articolo_id,
                ImportInventari.quantita_esistente.label("giac"),
                func.coalesce(func.sum(R.quantita_inserita), 0).label("ril")
            )
            .outerjoin(
                R,
                (R.articolo_id == ImportInventari.articolo_id) & (R.inventario_id == inventario_id)
            )
            .filter(ImportInventari.inventario_id == inventario_id)
            .group_by(ImportInventari.articolo_id, ImportInventari.quantita_esistente)
            .all()
        )

        dep = Inventario.query.get(inventario_id).deposito

        movimenti_fix = []

        # 2️⃣ Costruisco i movimenti per articoli presenti in ImportInventari
        for row in result:
            giac = row.giac
            ril = row.ril
            fix = ril - giac  # regola generale

            if fix != 0:
                movimenti_fix.append(
                    RettificaInventario(
                        articolo_id=row.articolo_id,
                        giacenza=giac,
                        rilevazione=ril,
                        rettifica=fix,
                        utente_id=current_user.id,
                        timestamp=datetime.now(),
                        inventario_id=inventario_id,
                        deposito=dep
                    )
                )

        # 3️⃣ Query extra: articoli presenti solo in InventarioRiga (senza import iniziale)
        extra_rows = (
            db.session.query(
                R.articolo_id,
                func.sum(R.quantita_inserita).label("ril")
            )
            .filter(R.inventario_id == inventario_id)
            .filter(~R.articolo_id.in_([r.articolo_id for r in result]))  # escludo quelli già gestiti
            .group_by(R.articolo_id)
            .all()
        )

        for r in extra_rows:
            # qui giac = 0, quindi fix = ril
            movimenti_fix.append(
                RettificaInventario(
                    articolo_id=r.articolo_id,
                    giacenza=0,
                    rilevazione=r.ril,
                    rettifica=r.ril,
                    utente_id=current_user.id,
                    timestamp=datetime.now(),
                    inventario_id=inventario_id
                )
            )

        # 4️⃣ Salvataggio in DB
        if movimenti_fix:
            db.session.add_all(movimenti_fix)
            db.session.commit()
            logger.info(f"💾 Creati {len(movimenti_fix)} movimenti di rettifica")

            return jsonify({"success": True, "rettifiche": len(movimenti_fix)}), 200
        else:
            return jsonify({"success": True, "message": "Nessuna rettifica necessaria"}), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ Errore in rettifica_inventario: {e}")
        return jsonify({"success": False, "message": "Errore durante la rettifica"}), 500


@inventario_bp.route("/set_rettifica", methods=["POST"])
def set_rettifica():
    """
    Imposta il flag fix_movements a True per l'inventario richiesto.
    """
    logger.info("📥 Route /set_rettifica chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    try:
        inventario = Inventario.query.get(inventario_id)
        if not inventario:
            return jsonify({"success": False, "message": "Inventario non trovato"}), 404

        inventario.fix_movements = True
        db.session.commit()
        logger.info(f"✅ Stato fix_movements impostato a True per inventario {inventario_id}")

    except Exception as e:
        logger.error(f"❌ Errore durante l'aggiornamento: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante l'aggiornamento: {str(e)}"}), 500

    return jsonify({"success": True, "message": "Stato aggiornato"})


@inventario_bp.route("/set_import", methods=["POST"])
def set_import():
    """
    Imposta il flag export_inventario a True per l'inventario richiesto.
    """
    logger.info("📥 Route /set_import chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    try:
        inventario = Inventario.query.get(inventario_id)
        if not inventario:
            return jsonify({"success": False, "message": "Inventario non trovato"}), 404

        inventario.export_inventario = True
        db.session.commit()
        logger.info(f"✅ Stato export_inventario impostato a True per inventario {inventario_id}")

    except Exception as e:
        logger.error(f"❌ Errore durante l'aggiornamento: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante l'aggiornamento: {str(e)}"}), 500

    return jsonify({"success": True, "message": "Stato aggiornato"})


@inventario_bp.route("/clear_rettifica", methods=["POST"])
def clear_rettifica():
    """
    Imposta il flag fix_movements a False per l'inventario richiesto.
    """
    logger.info("📥 Route /clear_rettifica chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    try:
        inventario = Inventario.query.get(inventario_id)
        if not inventario:
            return jsonify({"success": False, "message": "Inventario non trovato"}), 404

        inventario.fix_movements = False
        db.session.commit()
        logger.info(f"✅ Stato fix_movements impostato a False per inventario {inventario_id}")

    except Exception as e:
        logger.error(f"❌ Errore durante l'aggiornamento: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante l'aggiornamento: {str(e)}"}), 500

    return jsonify({"success": True, "message": "Stato aggiornato"})


@inventario_bp.route("/clear_import", methods=["POST"])
def clear_import():
    """
    Imposta il flag export_inventario a False per l'inventario richiesto.
    """
    logger.info("📥 Route /clear_import chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    try:
        inventario = Inventario.query.get(inventario_id)
        if not inventario:
            return jsonify({"success": False, "message": "Inventario non trovato"}), 404

        inventario.export_inventario = False
        db.session.commit()
        logger.info(f"✅ Stato export_inventario impostato a False per inventario {inventario_id}")

    except Exception as e:
        logger.error(f"❌ Errore durante l'aggiornamento: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante l'aggiornamento: {str(e)}"}), 500

    return jsonify({"success": True, "message": "Stato aggiornato"})


@inventario_bp.route("/pulisci_importazione", methods=["POST"])
def delete_import_esistente():
    """
    Cancella i dati importati per l'inventario richiesto.
    """
    logger.info("📥 Route /pulisci_importazione chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    try:
        num_deleted = ImportInventari.query.filter_by(inventario_id=inventario_id).delete()
        db.session.commit()
        logger.info(f"✅ Cancellati {num_deleted} record di importazione per inventario {inventario_id}")
        inventario = Inventario.query.get(inventario_id)
        if inventario:
            inventario.export_inventario = False
            db.session.commit()
            logger.info(f"✅ Stato export_inventario resettato per inventario {inventario_id}")

    except Exception as e:
        logger.error(f"❌ Errore durante la cancellazione: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante la cancellazione: {str(e)}"}), 500

    return jsonify({"success": True, "deleted": num_deleted})


@inventario_bp.route("/esporta_rettifiche", methods=["POST"])
def esporta_rettifiche():
    from tools.esportazioni import genera_file

    logger.info("📥 Route /esporta_rettifiche chiamata")
    inventario_id = request.json.get("inventario_id")
    data_rettifica = request.json.get("data_rettifica")
    genera_file(inventario_id, data_rettifica)
    return jsonify({"success": True, "message": "File generato"}), 200


@inventario_bp.route("/pulisci_fix", methods=["POST"])
def delete_fix_esistente():
    """
    Cancella i dati importati per l'inventario richiesto.
    """
    logger.info("📥 Route /pulisci_fix chiamata")
    inventario_id = request.json.get("inventario_id")
    if not inventario_id:
        return jsonify({"success": False, "message": "ID inventario mancante"}), 400

    try:
        num_deleted = RettificaInventario.query.filter_by(inventario_id=inventario_id).delete()
        db.session.commit()
        logger.info(f"✅ Cancellati {num_deleted} record di rettifica per inventario {inventario_id}")
        inventario = Inventario.query.get(inventario_id)
        if inventario:
            inventario.fix_movements = False
            db.session.commit()
            logger.info(f"✅ Stato fix_movements resettato per inventario {inventario_id}")

    except Exception as e:
        logger.error(f"❌ Errore durante la cancellazione: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante la cancellazione: {str(e)}"}), 500

    return jsonify({"success": True, "deleted": num_deleted})


@inventario_bp.route("/importa_inventario", methods=["POST"])
@login_required
def importa_inventario():
    logger.info("📥 Route /importa_inventario chiamata")
    try:
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({"error": "Nessun JSON ricevuto"}), 400

        inventario_id = data.get("inventario_id")
        from routes.esportazioni_teamsystem import _resolve_export_file
        _, _, file_inventario = _resolve_export_file(data.get("filename"))

        logger.debug(f"Parametri ricevuti: inventario_id={inventario_id}, file={file_inventario}")

        if not inventario_id:
            logger.debug("ID inventario mancante")
            return jsonify({"success": False, "message": "ID inventario mancante"}), 400

        replace = data.get("replace") is True
        inventario = Inventario.query.filter_by(id=inventario_id).with_for_update().first_or_404()
        if exists_import(inventario_id) and not replace:
            return jsonify(success=False, message="Dati già presenti. Riapri la selezione file."), 409
        dep = inventario.deposito
        # 4️⃣ Legge il file CSV
        righe_importate = []
        csv_encoding = "utf-8"
        with open(file_inventario, "rb") as f:
            logger.debug("🔍 Rilevo la codifica del file CSV...")
            raw_data = f.read(8192)
            result = chardet.detect(raw_data)
            csv_encoding = result.get("encoding", "utf-8") or "utf-8"
            logger.debug(f"✅ Encoding rilevato: {csv_encoding}")

        # ⚙️ Normalizza la codifica: ASCII → UTF-8
        if csv_encoding.lower() in ["ascii", "none", None]:
            logger.warning("⚠️ Encoding rilevato come ASCII, forzo UTF-8")
            csv_encoding = "utf-8"

        try:
            csvfile = open(file_inventario, "r", encoding="cp1252", errors="replace")
            # prova a leggere una riga per verificare che la codifica sia corretta
            csvfile.readline()
            csvfile.seek(0)
        except UnicodeDecodeError as e:
            logger.warning(f"⚠️ Errore di decoding con {csv_encoding}: {e}. Riprovo con latin-1")
            csvfile.close()
            csvfile = open(file_inventario, "r", encoding="latin-1", errors="replace")
        with csvfile:
            logger.debug("Leggo il file CSV...")
            reader = csv.DictReader(csvfile, delimiter="\t")

            # ✅ Controlla che il file abbia le colonne attese
            col_articolo = "Codice Articolo"
            col_descrizione = "Descrizione 1 Art."
            col_descrizione_aggiuntiva = "Descrizione 2 Art."
            col_quantita = "Qta-Giac-attuale"
            col_costo = "Costo acquisto"

            colonne_attese = {col_articolo, col_descrizione, col_descrizione_aggiuntiva, col_quantita, col_costo}

            logger.debug(f"Colonne trovate: {reader.fieldnames}")
            logger.debug(f"Colonne attese: {colonne_attese}")

            if not colonne_attese.issubset(set(reader.fieldnames)):
                return jsonify({"success": False, "message": "File inventario non valido (colonne mancanti)"}), 400
            for row in reader:
                val = str(row[col_quantita]).strip()

                # Normalizzazione formato numerico
                if val == "" or val.lower() in {"none", "null"}:
                    qe = 0
                else:
                    # Gestisce formato europeo: "1.234,56" → "1234.56"
                    val = val.replace(".", "").replace(",", ".")
                    try:
                        qe = float(val)
                    except ValueError:
                        qe = 0

                riga = ImportInventari(
                    inventario_id=inventario_id,
                    articolo_id=row[col_articolo],
                    descrizione_articolo=row[col_descrizione]+" "+row[col_descrizione_aggiuntiva],
                    quantita_esistente=qe,
                    costo=float(row[col_costo].replace(",", "").replace(",", ".")) if row[col_costo] else 0.0,
                    utente_id=current_user.id,
                    timestamp=datetime.now(),
                    deposito=dep
                )
                if riga.articolo_id.strip()!="":
                    righe_importate.append(riga)
                    logger.debug(f"Riga importata: {riga}")

        if not righe_importate:
            return jsonify(success=False, message="Il file non contiene righe di inventario."), 400
        if replace:
            ImportInventari.query.filter_by(inventario_id=inventario_id).delete()
        # 5️⃣ Salva in DB
        db.session.bulk_save_objects(righe_importate)

        # 6️⃣ Aggiorna stato inventario
        inventario.export_inventario = True

        db.session.commit()

        # 7️⃣ Prepara risposta con dati aggiornati
        inventari = Inventario.query.all()
        data = [
            {
                "id": i.id,
                "data_inventario": i.data_inventario,
                "export_inventario": i.export_inventario,
                "fix_movements": i.fix_movements
            }
            for i in inventari
        ]
        logger.debug(f"Dati inventari aggiornati: {data}")
        return jsonify({"success": True, "inventari": data})

    except IntegrityError:
        logger.error("Errore di integrità nel salvataggio")
        db.session.rollback()
        return jsonify({"success": False, "message": "Errore di integrità nel salvataggio"}), 500
    except Exception as e:
        logger.error(f"Errore durante importazione: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "message": f"Errore durante importazione: {str(e)}"}), 500


@inventario_bp.route("/lista_inventari")
@login_required
def lista_inventari():
    inventari = (
        db.session.query(
            Inventario.id,
            Inventario.data_inventario,
            Inventario.deposito,
            Inventario.export_inventario,
            Inventario.fix_movements,
            db.func.count(InventarioRiga.id).label("num_righe")
        )
        .outerjoin(InventarioRiga, Inventario.id == InventarioRiga.inventario_id)
        .group_by(Inventario.id)
        .order_by(Inventario.data_inventario.desc())
        .all()
    )

    lista = []
    for inv in inventari:
        lista.append({
            "id": inv.id,
            "data": inv.data_inventario.strftime("%d-%m-%Y"),
            "deposito": inv.deposito,
            "export_inventario": inv.export_inventario,
            "fix_movements": inv.fix_movements,
            "num_righe": inv.num_righe
        })

    return jsonify(success=True, inventari=lista)


@inventario_bp.route("/inventario_aggregato/<int:inventario_id>")
@login_required
def inventario_aggregato(inventario_id):
    from sqlalchemy import func

    righe = (
        db.session.query(
            InventarioRiga.articolo_id,
            func.sum(InventarioRiga.quantita_inserita).label("quantita_totale")
        )
        .filter(InventarioRiga.inventario_id == inventario_id)
        .group_by(InventarioRiga.articolo_id)
        .all()
    )

    risultati = []
    for cod_art, quantita in righe:
        articolo = Articoli.query.get(cod_art)
        risultati.append({
            "cod_art": cod_art,
            "descrizione": f"{articolo.descrizione} {articolo.descrizione_aggiuntiva}" if articolo else "",
            "quantita": quantita
        })

    return jsonify({"success": True, "inventario": risultati})


@inventario_bp.route('/modifica_data/<int:id>', methods=['POST'])
@login_required
def modifica_data_inventario(id):
    data = request.get_json()
    nuova_data = data.get('nuova_data')
    inventario = Inventario.query.get(id)
    if inventario:
        inventario.data_inventario = nuova_data
        db.session.commit()
        return jsonify(success=True)
    return jsonify(success=False), 404


@inventario_bp.route('/elimina/<int:id>', methods=['DELETE'])
def elimina_inventario(id):
    inventario = Inventario.query.get(id)
    if inventario:
        db.session.delete(inventario)
        db.session.commit()
        return jsonify(success=True)
    return jsonify(success=False), 404


@inventario_bp.route('/movimenti_articolo/<int:inventario_id>/<string:cod_art>')
def movimenti_articolo(inventario_id, cod_art):
    logger.info(f"Chiamata a route movimenti articolo {cod_art} su inventario {inventario_id}")
    try:
        righe = InventarioRiga.query.filter_by(inventario_id=inventario_id, articolo_id=cod_art).all()
        logger.debug(f"Contenuto query: \n{righe}")
        movimenti = [{
            "quantita": r.quantita_inserita,
            "descrizione": articolo_by_idMov(r.id).json["descrizione"],
            "utente": get_nome_utente(r.utente_id),
            "data": r.timestamp.strftime("%d/%m/%Y %H:%M") if r.timestamp else ""
        } for r in righe]
        logger.debug("Contenuto movimenti:\n" + json.dumps(movimenti, indent=2, ensure_ascii=False))

        return jsonify({"success": True, "movimenti": movimenti})
    except Exception as e:
        logger.warning(f"Errore: {str(e)}")
        return jsonify({"success": False, "error": str(e)})


def get_nome_utente(user_id):
    utente = User.query.filter_by(id=user_id).first()
    logger.debug(f"Utente caricato: {utente}")
    username = utente.name + " " + utente.surname
    return username


@inventario_bp.route('/elimina_movimenti/<int:inventario_id>/<string:cod_art>', methods=['DELETE'])
def elimina_movimenti_articolo(inventario_id, cod_art):
    logger.info(f"Chiamata a route elimina movimenti articolo {cod_art} su inventario {inventario_id}")
    try:
        num = InventarioRiga.query.filter_by(inventario_id=inventario_id, articolo_id=cod_art).delete()
        db.session.commit()
        logger.info("Cancellazione effettuata con successo!")
        return jsonify({"success": True, "deleted": num})
    except Exception as e:
        logger.warning(f"Errore: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "error": str(e)})


@inventario_bp.route('/elimina_movimento/<int:inventario_id>/<string:id_mov>', methods=['DELETE'])
def elimina_movimento(inventario_id, id_mov):
    logger.info(f"Chiamata a route elimina movimento {id_mov} su inventario {inventario_id}")
    try:
        num = InventarioRiga.query.filter_by(inventario_id=inventario_id, id=id_mov).delete()
        db.session.commit()
        logger.info("Cancellazione effettuata con successo!")
        return jsonify({"success": True, "deleted": num})
    except Exception as e:
        logger.warning(f"Errore: {str(e)}")
        db.session.rollback()
        return jsonify({"success": False, "error": str(e)})


@inventario_bp.route('/dati_movimento/<int:inventario_id>/<string:id_mov>', methods=['GET'])
@login_required
def dati_movimento(inventario_id, id_mov):
    logger.info(f"Chiamata a route dati movimento {id_mov} su inventario {inventario_id}")
    try:
        riga = InventarioRiga.query.filter_by(inventario_id=inventario_id, id=id_mov).first()
        if not riga:
            return jsonify({"success": False, "error": "Movimento non trovato"}), 404

        dati = {
            "id": riga.id,
            "cod_art": riga.articolo_id,
            "descrizione": articolo_by_idMov(riga.id).json["descrizione"],
            "barcode": riga.barcode_articolo,
            "quantita_inserita": riga.quantita_inserita,
            "formula_quantita": riga.formula_quantita,
            "num_pedane": riga.num_pedane,
            "num_cartoni": riga.num_cartoni,
            "num_pezzi_sciolti": riga.num_pezzi_sciolti,
            "ppc": riga.ppc,
            "cpp": riga.cpp,
            "utente_id": riga.utente_id,
            "has_versions": riga.has_versions,
            "timestamp": riga.timestamp.strftime("%d/%m/%Y %H:%M") if riga.timestamp else ""
        }

        return jsonify({"success": True, "dati_movimento": dati})
    except Exception as e:
        logger.warning(f"Errore: {str(e)}")
        return jsonify({"success": False, "error": str(e)}), 500


def normalize(v):
    if v is None:
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        try:
            return float(v)
        except (ValueError, TypeError):
            return str(v).strip()


@inventario_bp.route('/modifica_dati_movimento/<int:inventario_id>/<string:id_mov>', methods=['POST'])
@login_required
def modifica_dati_movimento(inventario_id, id_mov):
    logger.info(f"Chiamata a route modifica dati movimento {id_mov} su inventario {inventario_id}")

    campi_da_controllare = [
        "quantita_inserita",
        "num_pedane",
        "num_cartoni",
        "num_pezzi_sciolti",
        "ppc",
        "cpp"
    ]

    try:
        riga = InventarioRiga.query.filter_by(inventario_id=inventario_id, id=id_mov).first()
        if not riga:
            return jsonify({"success": False, "error": "Movimento non trovato"}), 404

        nuovi_dati = request.get_json()
        if "formula_quantita" in nuovi_dati:
            try:
                nuovi_dati = parse_quantity(nuovi_dati["formula_quantita"], nuovi_dati.get("cpp"), nuovi_dati.get("ppc"))
            except ValueError as exc:
                return jsonify(success=False, error=str(exc)), 400
        elif riga.formula_quantita:
            return jsonify(success=False, error="Ricarica la pagina per modificare la formula."), 400
        da_salvare = riga.formula_quantita != nuovi_dati.get("formula_quantita")
        for c in campi_da_controllare:
            old_val = normalize(getattr(riga, c))
            new_val = normalize(nuovi_dati[c])
            if old_val != new_val:
                logger.debug(f"{c}: {old_val} e {new_val} non sono uguali")
                da_salvare = True
        logger.debug(f"Da salvare: {da_salvare}")
        if da_salvare:
            # salva nuova versione
            riga.formula_quantita = nuovi_dati.get("formula_quantita")
            riga.quantita_inserita = nuovi_dati["quantita_inserita"]
            riga.num_pedane = nuovi_dati["num_pedane"]
            riga.num_cartoni = nuovi_dati["num_cartoni"]
            riga.num_pezzi_sciolti = nuovi_dati["num_pezzi_sciolti"]
            riga.ppc = nuovi_dati["ppc"]
            riga.cpp = nuovi_dati["cpp"]
            riga.utente_id = current_user.id
            riga.timestamp = datetime.now()
            riga.has_versions = True  # Indica che ci sono versioni di questa riga

            versione = InventarioRigaVersione(
                riga_id=riga.id,
                deposito=riga.deposito,
                utente_id=current_user.id,
                formula_quantita=riga.formula_quantita,
                quantita_inserita=nuovi_dati["quantita_inserita"],
                num_pedane=nuovi_dati["num_pedane"],
                num_cartoni=nuovi_dati["num_cartoni"],
                num_pezzi_sciolti=nuovi_dati["num_pezzi_sciolti"],
                ppc=nuovi_dati["ppc"],
                cpp=nuovi_dati["cpp"]
            )

            db.session.add(versione)
            db.session.commit()

            return jsonify({"success": True, "message": "Movimento aggiornato con successo"})
            # return jsonify({"success": True, "dati_movimento": nuovi_dati})
        else:
            return jsonify({"success": True, "message": "Nessuna modifica necessaria"}), 200
    except Exception as e:
        logger.warning(f"Errore: {str(e)}")
        return jsonify({"success": False, "error": str(e)}), 500


@inventario_bp.route('/recovery')
def aggiorna_articolo_id_certi():
    """
    Aggiorna inventario_righe.articolo_id solo nei casi certi:
    - descrizione unica in articoli
    - oppure barcode unico in barcode
    - oppure entrambi univoci e concordi
    """
    righe = InventarioRiga.query.all()
    aggiornati = 0

    for riga in righe:
        descr = (riga.descrizione_articolo or '').strip().lower()
        bar = (riga.barcode_articolo or '').strip()

        cod_descr = None
        cod_bar = None

        # --- Ricerca per descrizione
        if descr:
            articoli_match = Articoli.query.filter(
                func.lower(func.trim(Articoli.descrizione)) == descr
            ).all()
            if len(articoli_match) == 1:
                cod_descr = articoli_match[0].cod_art

        # --- Ricerca per barcode
        if bar:
            barcode_match = Barcode.query.filter(Barcode.cod_bar == bar).all()
            codici_bar = list({b.cod_art for b in barcode_match})
            if len(codici_bar) == 1:
                cod_bar = codici_bar[0]

        # --- Decisione
        nuovo_cod = None
        if cod_descr and not cod_bar:
            nuovo_cod = cod_descr
        elif cod_bar and not cod_descr:
            nuovo_cod = cod_bar
        elif cod_descr and cod_bar and cod_descr == cod_bar:
            nuovo_cod = cod_descr

        # --- Aggiorno solo se certo
        if nuovo_cod:
            riga.articolo_id = nuovo_cod
            aggiornati += 1

    db.session.commit()
    print(f"Aggiornate {aggiornati} righe certe.")
