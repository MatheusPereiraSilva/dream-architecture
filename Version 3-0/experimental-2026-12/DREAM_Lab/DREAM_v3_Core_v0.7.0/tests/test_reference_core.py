import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dream_v3.errors import ContractViolation
from dream_v3.feedback import FeedbackValidationPolicy
from dream_v3.gate import HygieneGate
from dream_v3.influence import InfluencePolicyEngine
from dream_v3.migration import migrate_v2
from dream_v3.models import FeedbackEventType, GateAction, GroundingStatus, InfluenceState
from dream_v3.trace import InMemoryTraceStore


V2 = {"id":"eu_legacy_001","user_id":"user_42","conversation_id":"conv_1","summary":"User prefers Python for desktop prototypes.","created_at":"2026-01-12T10:00:00Z","ttl_seconds":2419200,"expires_at":"2026-02-09T10:00:00Z","tier":"cold","access_count":2,"last_accessed_at":"2026-01-20T10:00:00Z","opt_in":True}


class ReferenceCoreTests(unittest.TestCase):
    def memory(self): return migrate_v2(V2, migrated_at="2026-07-19T00:00:00Z")

    def test_migration_is_conservative(self):
        m=self.memory(); self.assertEqual(m.memory_id,V2["id"]); self.assertEqual(m.epistemic.confidence,0.5); self.assertEqual(m.influence.score,0.0); self.assertEqual(m.influence.state,InfluenceState.DORMANT); self.assertEqual(m.retention.meaningful_revisits,2)

    def test_migration_rejects_missing_consent(self):
        bad=dict(V2,opt_in=False)
        with self.assertRaises(ContractViolation): migrate_v2(bad)

    def test_influence_excludes_retention_signals(self):
        a=self.memory(); b=copy.deepcopy(a); b.retention.meaningful_revisits=999; b.retention.ttl_seconds=999999999
        engine=InfluencePolicyEngine(); da=engine.evaluate(a,salience=.8,temporal_relevance=.4); db=engine.evaluate(b,salience=.8,temporal_relevance=.4)
        self.assertEqual(da.score,db.score); self.assertIn("retention_signals_excluded=true",da.explanation)

    def test_quarantine_overrides_high_score(self):
        m=self.memory(); m.influence.state=InfluenceState.QUARANTINED; m.governance.quarantine_reason="conflict"; m.epistemic.contradiction_score=.9
        influence=InfluencePolicyEngine().evaluate(m,salience=1,temporal_relevance=1); decision=HygieneGate(InMemoryTraceStore()).decide(m,influence)
        self.assertEqual(decision.action,GateAction.QUARANTINE)

    def test_conflict_never_allows_normally(self):
        m=self.memory(); m.epistemic.grounding_status=GroundingStatus.CONFLICTED; m.influence.state=InfluenceState.CONFLICTED
        influence=InfluencePolicyEngine().evaluate(m,salience=1,temporal_relevance=1); decision=HygieneGate(InMemoryTraceStore()).decide(m,influence)
        self.assertIn(decision.action,{GateAction.ARBITRATE,GateAction.QUARANTINE})

    def test_stale_memory_is_not_injected(self):
        m=self.memory(); m.epistemic.grounding_status=GroundingStatus.STALE; m.influence.state=InfluenceState.LOW_INFLUENCE
        influence=InfluencePolicyEngine().evaluate(m,salience=1,temporal_relevance=1); decision=HygieneGate(InMemoryTraceStore()).decide(m,influence)
        self.assertEqual(decision.action,GateAction.LOW_INFLUENCE); self.assertIn("STALE_REQUIRES_RECALIBRATION",decision.reason_codes)

    def test_broken_lineage_is_blocked(self):
        m=self.memory(); m.provenance.integrity_status="BROKEN"; m.epistemic.confidence=.95; m.epistemic.source_reliability=.95
        influence=InfluencePolicyEngine().evaluate(m,salience=1,temporal_relevance=1); decision=HygieneGate(InMemoryTraceStore()).decide(m,influence)
        self.assertEqual(decision.action,GateAction.BLOCK); self.assertIn("BROKEN_LINEAGE",decision.reason_codes)

    def test_exposure_events_cannot_reward(self):
        policy=FeedbackValidationPolicy()
        for event in (FeedbackEventType.RETRIEVED,FeedbackEventType.INJECTED,FeedbackEventType.USED):
            effect=policy.evaluate(event); self.assertFalse(effect.may_update_ttl); self.assertFalse(effect.may_update_confidence)

    def test_confirmation_requires_evidence(self):
        with self.assertRaises(ContractViolation): FeedbackValidationPolicy().evaluate(FeedbackEventType.CONFIRMED)

    def test_trace_chain_is_valid(self):
        m=self.memory(); influence=InfluencePolicyEngine().evaluate(m,salience=.8,temporal_relevance=.4); store=InMemoryTraceStore(); HygieneGate(store).decide(m,influence)
        self.assertTrue(store.verify_chain()); self.assertEqual(len(store.records),1)


if __name__ == "__main__": unittest.main()
