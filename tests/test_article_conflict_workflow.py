import inspect
import unittest
from datetime import datetime
from unittest.mock import patch
from types import SimpleNamespace
from sqlalchemy import event
from models import Articoli,ImportConflict,ImportConflictAction,ImportConflictResolution
from extensions import db
from tools.article_conflict_workflow import (conflict_fingerprint,conflict_view,deduplicate_pending,
    resolve_instruction,ConflictChanged,ConflictContext)
from tools.importazioni import _parse_matrixws_article_row
from tests import test_article_import_conflicts as fixtures


class WorkflowTests(fixtures.ArticleImportConflictTests):
    # Reuse fixture only; run its regression tests from the original module.
    test_description_conflict_does_not_block_prices_and_is_deduplicated=None
    test_saved_description_rule_applies_independently_of_price=None
    test_recoding_is_only_proposed_when_old_code_absent=None
    test_merge_preserves_legacy_references_and_deduplicates_same_label=None
    test_collision_rolls_back_all_reference_changes=None
    test_flat_legacy_payload_is_readable_without_stale_price=None
    test_api_shows_legacy_conflicts_and_audits_merge_of_all_duplicates=None
    test_different_label_links_block_merge=None
    test_description_resolution_does_not_restore_historical_price=None

    def conflict(self,payload=None,kind='CODICE_RIASSEGNATO_O_DESC_DISCORDANTE'):
        row=ImportConflict(type=kind,status='pending',payload=payload or {'cod_art':'NEW','csv':{'descrizione':'Changed','descrizione_aggiuntiva':'New Brand'},'db':{'descrizione':'Same','descrizione_aggiuntiva':'Brand'}})
        db.session.add(row);db.session.commit();return row

    def decide(self,row,action,**kw):
        return resolve_instruction(dict(id=row.id,revision=conflict_view(row)['revision'],action=action,**kw),None)

    def test_optional_blank_and_zero_values_do_not_abort_or_disappear(self):
        for value in [None,'','   ']:
            row=self.row();row['M-DESCRAGG']=value
            self.assertTrue(self.run_import([row])['success'])
        row=self.row();row.pop('M-DESCRAGG');self.assertTrue(self.run_import([row])['success'])
        for value in [0,'0']:
            row=dict(self.row(),**{'M-PREZZO(3)':value,'M-COSTOULA':value,'M-ALIVA':value})
            parsed=_parse_matrixws_article_row(row)
            self.assertEqual((parsed['prezzo_3'],parsed['costo'],parsed['aliquota_iva']),(0,0,0))
        for value in ['NaN','Infinity','-Infinity']:
            with self.assertRaises(ValueError):_parse_matrixws_article_row(dict(self.row(),**{'M-PREZZO(3)':value}))

    def test_no_spurious_conflict_for_null_and_empty(self):
        article=db.session.get(Articoli,'NEW');article.descrizione_aggiuntiva=None;db.session.commit()
        row=self.row(description='Same');row['M-DESCRAGG']=''
        self.assertTrue(self.run_import([row])['success'])
        self.assertEqual(ImportConflict.query.count(),0)

    def test_grouping_ignores_historical_prices_but_not_article_pairs(self):
        p={'cod_art_csv':'NEW','descrizione_csv':'Same','prezzo_csv':1,'match_db':{'cod_art':'OLD','descrizione':'Same','prezzo':2}}
        a=self.conflict(p,'DESCRIZIONE_DIVERGENTE');p2={**p,'prezzo_csv':99}
        b=self.conflict(p2,'DESCRIZIONE_DIVERGENTE')
        different=self.conflict({**p,'cod_art_csv':'OTHER'},'DESCRIZIONE_DIVERGENTE')
        self.assertEqual(conflict_fingerprint(a.type,a.payload),conflict_fingerprint(b.type,b.payload))
        self.assertNotEqual(conflict_fingerprint(a.type,a.payload),conflict_fingerprint(different.type,different.payload))
        removed_id=b.id
        result=deduplicate_pending();db.session.commit()
        self.assertEqual(result,{'removed':1,'remaining':2})
        audit=ImportConflictAction.query.filter_by(action='DEDUPLICATE').one()
        self.assertEqual(len(audit.before['rows']),2)
        self.assertEqual(audit.after['removed_ids'],[removed_id])
        self.assertEqual(deduplicate_pending()['removed'],0)

    def test_field_instructions_apply_immediately_and_on_next_import(self):
        row=self.conflict()
        self.decide(row,'FIELDS',fields={'descrizione':'KEEP_DB','descrizione_aggiuntiva':'KEEP_CSV'},mode='ALWAYS')
        article=db.session.get(Articoli,'NEW')
        self.assertEqual((article.descrizione,article.descrizione_aggiuntiva),('Same','New Brand'))
        self.assertEqual(article.prezzo_3,9)
        incoming=self.row(description='Changed Again',price='14');incoming['M-DESCRAGG']='Another Brand'
        self.assertTrue(self.run_import([incoming])['success'])
        article=db.session.get(Articoli,'NEW')
        self.assertEqual((article.descrizione,article.descrizione_aggiuntiva,article.prezzo_3),('Same','Another Brand',14))
        self.assertEqual(ImportConflict.query.filter_by(status='pending').count(),0)
        self.assertEqual(ImportConflictAction.query.filter_by(action='FIELDS').count(),1)

    def test_keep_separate_is_a_persistent_pair_instruction(self):
        p={'cod_art_csv':'NEW','descrizione_csv':'Same','descrizione_aggiuntiva_csv':'Brand','match_db':{'cod_art':'OLD','descrizione':'Same','descrizione_aggiuntiva':'Brand'}}
        row=self.conflict(p,'DESCRIZIONE_DIVERGENTE')
        self.decide(row,'KEEP_SEPARATE')
        self.assertEqual(Articoli.query.count(),2)
        self.assertTrue(self.run_import([self.row(description='Same')])['success'])
        self.assertEqual(ImportConflict.query.filter_by(status='pending').count(),0)
        rule=ImportConflictResolution.query.one();self.assertEqual((rule.type,rule.field),('RICODIFICA_ARTICOLO','old_code'))

    def test_revision_and_replay_protect_other_changes(self):
        row=self.conflict();revision=conflict_view(row)['revision']
        db.session.get(Articoli,'NEW').descrizione='Manual edit';db.session.commit()
        with self.assertRaises(ConflictChanged):resolve_instruction(dict(id=row.id,revision=revision,action='KEEP_CSV'),None)
        db.session.rollback();self.assertEqual(ImportConflictResolution.query.count(),0)
        self.decide(row,'KEEP_DB')
        with self.assertRaises(ConflictChanged):self.decide(row,'KEEP_CSV')

    def test_latest_intent_overrides_old_always_but_only_for_matching_values(self):
        row=self.conflict();self.decide(row,'KEEP_DB',mode='ALWAYS')
        other=self.conflict();self.decide(other,'KEEP_CSV',mode='CONDITIONAL')
        ctx=ConflictContext()
        self.assertEqual(ctx.rule('CODICE_RIASSEGNATO_O_DESC_DISCORDANTE','NEW','descrizione','Changed','Same').action,'KEEP_CSV')
        self.assertEqual(ctx.rule('CODICE_RIASSEGNATO_O_DESC_DISCORDANTE','NEW','descrizione','Different','Same').action,'KEEP_DB')

    def test_one_decision_handles_duplicates_without_multiplying_rules(self):
        row=self.conflict()
        for _ in range(10):db.session.add(ImportConflict(type=row.type,status='pending',payload=row.payload))
        db.session.commit();result=self.decide(row,'KEEP_DB')
        self.assertEqual(result['duplicates_resolved'],11)
        self.assertEqual(ImportConflictResolution.query.count(),2)
        self.assertEqual(ImportConflict.query.filter_by(status='resolved').count(),11)

    def test_failed_decision_rolls_back_article_rules_and_audit(self):
        row=self.conflict()
        try:
            with patch.object(db.session,'commit',side_effect=RuntimeError('failure')):self.decide(row,'KEEP_CSV')
        except RuntimeError:db.session.rollback()
        self.assertEqual(db.session.get(Articoli,'NEW').descrizione,'Same')
        self.assertEqual(ImportConflictResolution.query.count(),0);self.assertEqual(ImportConflictAction.query.count(),0)

    def test_import_lookup_queries_do_not_scale_per_conflicting_article(self):
        counts=[]
        for size in [5,55]:
            db.session.execute(ImportConflict.__table__.delete());db.session.execute(ImportConflictResolution.__table__.delete())
            db.session.execute(Articoli.__table__.delete())
            db.session.add_all([Articoli(cod_art=f'A{i}',id_art=i+100,descrizione='Old',descrizione_aggiuntiva=None) for i in range(size)])
            db.session.commit();calls=[]
            def track(conn,cursor,statement,parameters,context,executemany):
                if statement.lstrip().upper().startswith('SELECT'):calls.append(statement)
            event.listen(db.engine,'before_cursor_execute',track)
            try:result=self.run_import([self.row(code=f'A{i}',description='Updated') for i in range(size)])
            finally:event.remove(db.engine,'before_cursor_execute',track)
            self.assertTrue(result['success']);counts.append(len(calls))
        self.assertLessEqual(counts[1],counts[0]+2)
