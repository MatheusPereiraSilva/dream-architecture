from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).parents[1]/"src"))

from dream_v3.consolidation import SemanticConsolidationEngine
from dream_v3.contradiction import ClaimProjection, ContradictionDetector
from dream_v3.errors import ContractViolation
from dream_v3.maintenance import AsyncMaintenanceCycle
from dream_v3.migration import migrate_v2
from dream_v3.models import GroundingStatus, InfluenceState, RepresentationLayer
from dream_v3.pruning import PruningCandidateAnalyzer, PruningRecommendation
from dream_v3.reconciliation import EpistemicReconciliationEngine, ReconciliationStatus
from dream_v3.store import InMemoryVersionedMemoryStore
from dream_v3.trace import InMemoryTraceStore


def legacy(mid,text,owner="alice",created="2025-01-01T00:00:00Z"):
    return {"id":mid,"user_id":owner,"conversation_id":"c","summary":text,"created_at":created,"ttl_seconds":604800,"expires_at":None,"tier":"cold","access_count":0,"last_accessed_at":None,"opt_in":True}


class HygieneMaintenanceTests(unittest.TestCase):
    def setUp(self): self.store=InMemoryVersionedMemoryStore(); self.traces=InMemoryTraceStore()
    def add(self,mid,text,owner="alice"):
        m=migrate_v2(legacy(mid,text,owner),migrated_at="2026-07-19T00:00:00Z"); self.store.put(m); return m

    def test_detector_groups_different_values(self):
        claims=(ClaimProjection("eu_a","alice","DREAM","version","2","2026-01-01T00:00:00Z"),ClaimProjection("eu_b","alice","dream","VERSION","3","2026-02-01T00:00:00Z"))
        groups=ContradictionDetector().detect(claims); self.assertEqual(len(groups),1); self.assertEqual(len(groups[0].claims),2)

    def test_detector_ignores_same_normalized_value(self):
        claims=(ClaimProjection("eu_a","alice","DREAM","status"," Active ","2026-01-01T00:00:00Z"),ClaimProjection("eu_b","alice","dream","STATUS","active","2026-02-01T00:00:00Z"))
        self.assertEqual(ContradictionDetector().detect(claims),())

    def test_reconciliation_prefers_stronger_evidence_without_calling_it_truth(self):
        a=self.add("eu_a","Deadline is August"); b=self.add("eu_b","Deadline is September"); a.epistemic.confidence=.9; a.epistemic.source_reliability=.95; a.provenance.integrity_status="INTACT"; self.store.put(a)
        group=ContradictionDetector().detect((ClaimProjection("eu_a","alice","deadline","month","August","2026-07-18T00:00:00Z"),ClaimProjection("eu_b","alice","deadline","month","September","2025-01-01T00:00:00Z")))[0]
        result=EpistemicReconciliationEngine(self.store,self.traces).reconcile(group); self.assertEqual(result.status,ReconciliationStatus.PREFERRED_EVIDENCE); self.assertEqual(result.preferred_memory_id,"eu_a")

    def test_close_evidence_remains_unresolved(self):
        self.add("eu_a","A"); self.add("eu_b","B"); group=ContradictionDetector().detect((ClaimProjection("eu_a","alice","x","value","A","2026-01-01T00:00:00Z"),ClaimProjection("eu_b","alice","x","value","B","2026-01-01T00:00:00Z")))[0]
        result=EpistemicReconciliationEngine(self.store,self.traces).reconcile(group); self.assertEqual(result.status,ReconciliationStatus.UNRESOLVED); self.assertIsNone(result.preferred_memory_id)

    def test_reconciliation_is_deterministic_for_same_group(self):
        self.add("eu_a","A"); self.add("eu_b","B"); group=ContradictionDetector().detect((ClaimProjection("eu_a","alice","x","value","A","2026-01-01T00:00:00Z"),ClaimProjection("eu_b","alice","x","value","B","2026-02-01T00:00:00Z")))[0]
        engine=EpistemicReconciliationEngine(self.store,self.traces); first=engine.reconcile(group); second=engine.reconcile(group)
        self.assertEqual(first.status,second.status); self.assertEqual(first.preferred_memory_id,second.preferred_memory_id); self.assertEqual(first.evidence,second.evidence)

    def test_recalibration_marks_nonpreferred_as_conflicted(self):
        a=self.add("eu_a","A"); b=self.add("eu_b","B"); a.epistemic.confidence=.95; a.epistemic.source_reliability=1; a.provenance.integrity_status="INTACT"; self.store.put(a)
        group=ContradictionDetector().detect((ClaimProjection("eu_a","alice","x","v","A","2026-07-18T00:00:00Z"),ClaimProjection("eu_b","alice","x","v","B","2025-01-01T00:00:00Z")))[0]; engine=EpistemicReconciliationEngine(self.store,self.traces); result=engine.reconcile(group); engine.apply_recalibration(group,result)
        loser=self.store.get("alice","eu_b").memory; self.assertEqual(loser.epistemic.grounding_status,GroundingStatus.CONFLICTED); self.assertEqual(loser.influence.state,InfluenceState.CONFLICTED); self.assertEqual(loser.influence.score,0)

    def test_consolidation_preserves_lineage(self):
        self.add("eu_a","User prefers Python"); self.add("eu_b","User prefers concise APIs"); result=SemanticConsolidationEngine(self.store,self.traces).consolidate(owner_id="alice",memory_ids=("eu_b","eu_a"))
        self.assertEqual(result.abstraction.representation_layer,RepresentationLayer.SEMANTIC_ABSTRACTION); self.assertEqual(result.abstraction.provenance.derived_from,["eu_a","eu_b"]); self.assertTrue(result.abstraction.provenance.compression_lineage); self.assertEqual(self.store.get("alice",result.abstraction.memory_id).version,1)

    def test_consolidation_rejects_quarantined_source(self):
        self.add("eu_a","A"); b=self.add("eu_b","B"); b.influence.state=InfluenceState.QUARANTINED; b.governance.quarantine_reason="conflict"; self.store.put(b)
        with self.assertRaises(ContractViolation): SemanticConsolidationEngine(self.store,self.traces).consolidate(owner_id="alice",memory_ids=("eu_a","eu_b"))

    def test_lineage_dependency_cannot_be_pruned(self):
        self.add("eu_a","A"); self.add("eu_b","B"); SemanticConsolidationEngine(self.store,self.traces).consolidate(owner_id="alice",memory_ids=("eu_a","eu_b")); m=self.store.get("alice","eu_a").memory
        analysis=PruningCandidateAnalyzer(self.store).analyze(m,marginal_utility=0,redundancy=1,now=datetime(2026,7,19,tzinfo=timezone.utc)); self.assertEqual(analysis.recommendation,PruningRecommendation.RETAIN); self.assertIn("LINEAGE_DEPENDENCY",analysis.reason_codes)

    def test_pruning_is_only_a_recommendation(self):
        m=self.add("eu_old","Old redundant fact"); analysis=PruningCandidateAnalyzer(self.store).analyze(m,marginal_utility=0,redundancy=1,now=datetime(2026,7,19,tzinfo=timezone.utc)); self.assertEqual(analysis.recommendation,PruningRecommendation.PRUNE_CANDIDATE); self.assertIsNotNone(self.store.get("alice","eu_old"))

    def test_maintenance_cycle_is_owner_scoped_and_traced(self):
        self.add("eu_a","A"); self.add("eu_b","B"); self.add("eu_other","Private","bob"); claims=(ClaimProjection("eu_a","alice","x","v","A","2026-01-01T00:00:00Z"),ClaimProjection("eu_b","alice","x","v","B","2026-01-01T00:00:00Z"),ClaimProjection("eu_other","bob","x","v","C","2026-01-01T00:00:00Z"))
        report=AsyncMaintenanceCycle(self.store,self.traces).run(owner_id="alice",claims=claims,apply_recalibration=False); self.assertEqual(len(report.conflicts),1); self.assertNotIn("eu_other",[x.memory_id for x in report.pruning]); self.assertTrue(self.traces.verify_chain())


if __name__=="__main__": unittest.main()
