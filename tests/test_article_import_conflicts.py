import unittest
import inspect
from contextlib import ExitStack
from decimal import Decimal
from unittest.mock import patch
from types import SimpleNamespace

from flask import Flask
from sqlalchemy import Integer, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles

from extensions import db
from models import Articoli, ImportRun, ImportConflict, ImportConflictAction, ImportConflictResolution, ProductLabel, ProductLabelArticle
from tools.article_conflicts import merge_articles, normalize_article_conflict
from tools.importazioni import import_articoli_matrixws


@compiles(JSONB, "sqlite")
def jsonb_sqlite(type_, compiler, **kwargs):
    return "JSON"


class ArticleImportConflictTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://")
        db.init_app(app)
        self.ctx = app.app_context()
        self.ctx.push()
        default = Articoli.__table__.c.id_art.server_default
        resolution_id_type = ImportConflictResolution.__table__.c.id.type
        action_id_type = ImportConflictAction.__table__.c.id.type
        try:
            Articoli.__table__.c.id_art.server_default = None
            ImportConflictResolution.__table__.c.id.type = Integer()
            ImportConflictAction.__table__.c.id.type = Integer()
            db.metadata.create_all(db.engine, tables=[m.__table__ for m in (
                Articoli, ImportRun, ImportConflict, ImportConflictAction, ImportConflictResolution, ProductLabel, ProductLabelArticle)])
        finally:
            Articoli.__table__.c.id_art.server_default = default
            ImportConflictResolution.__table__.c.id.type = resolution_id_type
            ImportConflictAction.__table__.c.id.type = action_id_type
        db.session.execute(text("CREATE TABLE import_inventario (id INTEGER PRIMARY KEY, articolo_id TEXT, id_art BIGINT REFERENCES articoli(id_art))"))
        db.session.execute(text("CREATE TABLE zbarcode_test (id INTEGER PRIMARY KEY, cod_art TEXT, id_art BIGINT REFERENCES articoli(id_art), UNIQUE(id_art))"))
        db.session.add_all([
            Articoli(cod_art="OLD", id_art=1, descrizione="Same", descrizione_aggiuntiva="Brand", prezzo_3=2, prezzo=2),
            Articoli(cod_art="NEW", id_art=2, descrizione="Same", descrizione_aggiuntiva="Brand", prezzo_3=9, prezzo=9),
        ])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        self.ctx.pop()

    def run_import(self, rows):
        with ExitStack() as stack:
            stack.enter_context(patch("tools.importazioni._fetch_matrixws_article_rows", return_value=(rows, False)))
            for name in ("update_task", "clear_task_status"):
                stack.enter_context(patch("tools.redis_utils." + name))
            stack.enter_context(patch("tools.importazioni.registra_importazione"))
            stack.enter_context(patch.object(db, "create_all"))
            return import_articoli_matrixws("test")

    def row(self, code="NEW", description="Changed", price="12,50"):
        return {"M-CODMAG": code, "M-DESCRIZIONE": description,
                "M-DESCRAGG": "Brand", "M-PREZZO(3)": price}

    def test_description_conflict_does_not_block_prices_and_is_deduplicated(self):
        first = self.run_import([self.row()])
        self.assertTrue(first["success"], first)
        self.assertEqual(db.session.get(Articoli, "NEW").prezzo_3, Decimal("12.5"))
        self.assertEqual(db.session.get(Articoli, "NEW").descrizione, "Same")
        self.assertEqual(ImportConflict.query.count(), 1)
        self.assertEqual(ImportRun.query.count(), 1)
        self.assertTrue(self.run_import([self.row(price="0")])["success"])
        self.assertEqual(ImportConflict.query.count(), 1)
        self.assertEqual(db.session.get(Articoli, "NEW").prezzo, 0)

    def test_saved_description_rule_applies_independently_of_price(self):
        db.session.add(ImportConflictResolution(id=1, type="CODICE_RIASSEGNATO_O_DESC_DISCORDANTE",
            entity_key="NEW", field="descrizione", action="KEEP_CSV", mode="ALWAYS"))
        db.session.commit()
        result = self.run_import([self.row()])
        self.assertTrue(result["success"], result)
        self.assertEqual(db.session.get(Articoli, "NEW").descrizione, "Changed")
        self.assertEqual(db.session.get(Articoli, "NEW").prezzo, Decimal("12.5"))
        self.assertEqual(ImportConflict.query.count(), 0)

    def test_recoding_is_only_proposed_when_old_code_absent(self):
        self.assertTrue(self.run_import([self.row(description="Same")])["success"])
        self.assertEqual(ImportConflict.query.filter_by(type="RICODIFICA_ARTICOLO").count(), 1)
        self.assertIsNotNone(db.session.get(Articoli, "OLD"))
        ImportConflict.query.delete()
        db.session.commit()
        self.assertTrue(self.run_import([self.row(description="Same"), self.row(code="OLD", description="Same")])["success"])
        self.assertEqual(ImportConflict.query.count(), 0)

    def test_merge_preserves_legacy_references_and_deduplicates_same_label(self):
        db.session.add(ProductLabel(id=1, base_code="NEW", prezzo=9))
        db.session.flush()
        db.session.add_all([ProductLabelArticle(article_code=code, label_id=1) for code in ("OLD", "NEW")])
        db.session.execute(text("INSERT INTO import_inventario VALUES (1, 'OLD', 1)"))
        db.session.execute(text("INSERT INTO zbarcode_test VALUES (1, 'OLD', 1)"))
        db.session.commit()
        merge_articles("OLD", "NEW")
        db.session.commit()
        self.assertIsNone(db.session.get(Articoli, "OLD"))
        self.assertEqual(db.session.get(Articoli, "NEW").prezzo_3, 9)
        self.assertEqual(ProductLabelArticle.query.count(), 1)
        self.assertEqual(tuple(db.session.execute(text("SELECT articolo_id,id_art FROM import_inventario")).one()), ("NEW", 2))
        self.assertEqual(tuple(db.session.execute(text("SELECT cod_art,id_art FROM zbarcode_test")).one()), ("NEW", 2))

    def test_collision_rolls_back_all_reference_changes(self):
        db.session.execute(text("INSERT INTO import_inventario VALUES (1, 'OLD', 1)"))
        db.session.execute(text("INSERT INTO zbarcode_test VALUES (1, 'OLD', 1), (2, 'NEW', 2)"))
        db.session.commit()
        with self.assertRaises(Exception):
            merge_articles("OLD", "NEW")
        db.session.rollback()
        self.assertIsNotNone(db.session.get(Articoli, "OLD"))
        self.assertEqual(db.session.execute(text("SELECT articolo_id FROM import_inventario")).scalar(), "OLD")

    def test_flat_legacy_payload_is_readable_without_stale_price(self):
        payload = normalize_article_conflict({"cod_art_csv": "NEW", "descrizione_csv": "Same", "prezzo_csv": 1,
            "match_db": {"cod_art": "OLD", "descrizione": "Same", "prezzo": 2}})
        self.assertEqual((payload["old_code"], payload["cod_art"]), ("OLD", "NEW"))
        self.assertEqual(payload["csv"]["descrizione"], "Same")
        self.assertNotIn("prezzo", payload["csv"])

    def test_api_shows_legacy_conflicts_and_audits_merge_of_all_duplicates(self):
        from flask import current_app
        from routes.settings import api_import_conflicts_next, resolve_conflict
        payload = {"cod_art_csv": "NEW", "descrizione_csv": "Same", "descrizione_aggiuntiva_csv": "Brand",
                   "match_db": {"cod_art": "OLD", "descrizione": "Same", "descrizione_aggiuntiva": "Brand"}}
        db.session.add_all([ImportConflict(type="DESCRIZIONE_DIVERGENTE", payload=payload, status="pending") for _ in range(2)])
        db.session.commit()
        with current_app.test_request_context("/settings/next_conflict"):
            data = inspect.unwrap(api_import_conflicts_next)().get_json()
        self.assertEqual(data["pending_count"], 2)
        self.assertEqual(data["conflict"]["payload"]["old_code"], "OLD")
        with current_app.test_request_context("/settings/resolve_conflict", method="POST",
                json={"id": data["conflict"]["id"], "revision":data['conflict']['revision'], "action": "MERGE"}), patch(
                "routes.settings.current_user", SimpleNamespace(id=1, is_authenticated=True)):
            result = inspect.unwrap(resolve_conflict)().get_json()
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["duplicates_resolved"], 2)
        self.assertEqual(ImportConflict.query.filter_by(status="pending").count(), 0)
        self.assertEqual(ImportConflict.query.first().payload["merge_result"]["new_code"], "NEW")

    def test_different_label_links_block_merge(self):
        db.session.add_all([ProductLabel(id=i, base_code=code, prezzo=1)
                            for i, code in ((1, "OLD"), (2, "NEW"))])
        db.session.flush()
        db.session.add_all([ProductLabelArticle(article_code=code, label_id=i)
                            for i, code in ((1, "OLD"), (2, "NEW"))])
        db.session.commit()
        with self.assertRaisesRegex(ValueError, "etichette diverse"):
            merge_articles("OLD", "NEW")
        db.session.rollback()
        self.assertEqual(Articoli.query.count(), 2)
        self.assertEqual(ProductLabelArticle.query.count(), 2)

    def test_description_resolution_does_not_restore_historical_price(self):
        from flask import current_app
        from routes.settings import resolve_conflict
        conflict = ImportConflict(type="CODICE_RIASSEGNATO_O_DESC_DISCORDANTE", status="pending",
            payload={"cod_art": "NEW", "csv": {"descrizione": "Updated", "prezzo": 1},
                     "db": {"descrizione": "Same", "prezzo": 2}})
        db.session.add(conflict)
        db.session.commit()
        from tools.article_conflict_workflow import conflict_view
        revision=conflict_view(conflict)['revision']
        with current_app.test_request_context("/settings/resolve_conflict", method="POST",
                json={"id": conflict.id, "revision":revision, "action": "KEEP_CSV"}),patch('routes.settings.current_user',SimpleNamespace(id=1,is_authenticated=True)):
            result = inspect.unwrap(resolve_conflict)().get_json()
        self.assertTrue(result["ok"], result)
        self.assertEqual(db.session.get(Articoli, "NEW").descrizione, "Updated")
        self.assertEqual(db.session.get(Articoli, "NEW").prezzo, 9)
        self.assertEqual(ImportConflictResolution.query.count(), 1)
