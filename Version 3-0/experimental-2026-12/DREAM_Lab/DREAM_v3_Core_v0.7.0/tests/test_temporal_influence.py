"""Adversarial regression tests for valid-time filtering and authorization binding."""
from dataclasses import replace
from pathlib import Path
import sys, unittest
sys.path.insert(0,str(Path(__file__).parents[1]/"src"))
from test_audit_regressions import memory
from dream_v3 import *
from dream_v3.models import GateAction, GroundingStatus, InfluenceState, TemporalValidity
from dream_v3.context import AuthorizedCandidate
from dream_v3.errors import ContractViolation

Y24="2024-01-01T00:00:00Z"
Y25="2025-01-01T00:00:00Z"
Y26="2026-01-01T00:00:00Z"
Y27="2027-01-01T00:00:00Z"
Q="Orion valve"

class TemporalTests(unittest.TestCase):
    def setUp(self):
        self.store=InMemoryVersionedMemoryStore(); self.traces=InMemoryTraceStore()
        self.engine=InfluencePolicyEngine(); self.gate=HygieneGate(self.traces)
        self.builder=GovernedContextBuilder(self.traces)
        self.pipe=GovernedMemoryPipeline(LexicalRetrievalEngine(self.store),self.engine,self.gate,self.builder)

    def old(self):
        m=memory("eu_old","Orion valve steel")
        m.epistemic.grounding_status=GroundingStatus.STALE
        m.temporal_validity=TemporalValidity(Y24,Y26,True)
        return m

    def new(self):
        m=memory("eu_new","Orion valve ceramic")
        m.temporal_validity=TemporalValidity(Y26)
        return m

    def gate_at(self,m,t):
        return self.gate.decide(m,self.engine.evaluate(m,salience=1,temporal_relevance=.5),query=Q,as_of=t)

    def run_at(self,t):
        return self.pipe.run(owner_id="alice",query=Q,as_of=t)

    def test_historical_query_only_returns_old(self):
        self.store.put(self.old()); self.store.put(self.new())
        result=self.run_at(Y25)
        self.assertEqual([e.memory_id for e in result.context.manifest.entries],["eu_old"])
        self.assertIn("HISTORICAL_AUTHORIZED",result.context.text)
        self.assertIn("as_of="+Y25,result.context.text)
        self.assertIn("valid_until="+Y26,result.context.text)
        self.assertTrue(self.traces.verify_chain())

    def test_current_query_only_returns_new(self):
        self.store.put(self.old()); self.store.put(self.new())
        self.assertEqual([e.memory_id for e in self.run_at(Y27).context.manifest.entries],["eu_new"])

    def test_half_open_boundaries(self):
        old=self.old(); new=self.new()
        self.assertEqual(self.gate_at(old,Y24).action,GateAction.ALLOW)
        self.assertEqual(self.gate_at(old,Y26).action,GateAction.LOW_INFLUENCE)
        self.assertEqual(self.gate_at(new,Y26).action,GateAction.ALLOW)

    def test_future_not_admitted(self):
        self.assertEqual(self.gate_at(self.new(),Y25).action,GateAction.LOW_INFLUENCE)

    def test_unknown_temporal_scope_fails_closed_direct(self):
        self.assertEqual(self.gate_at(self.old(),None).action,GateAction.LOW_INFLUENCE)

    def test_stale_without_verified_supersession_stays_blocked(self):
        m=self.old(); m.temporal_validity=TemporalValidity(Y24,Y26)
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.LOW_INFLUENCE)
        m.temporal_validity=None
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.LOW_INFLUENCE)

    def test_supersession_does_not_override_broken_or_missing_provenance(self):
        m=self.old(); m.provenance.integrity_status="BROKEN"
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.BLOCK)
        m=self.old(); m.provenance.source_anchors=[]
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.LOW_INFLUENCE)

    def test_supersession_does_not_override_quarantine_or_conflict_threshold(self):
        m=self.old(); m.influence.state=InfluenceState.QUARANTINED; m.governance.quarantine_reason="fixture"
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.QUARANTINE)
        m=self.old(); m.epistemic.contradiction_score=.9
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.QUARANTINE)

    def test_supersession_does_not_override_low_score(self):
        m=self.old(); m.epistemic.confidence=.01; m.epistemic.uncertainty=.99; m.epistemic.source_reliability=.01
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.LOW_INFLUENCE)

    def test_deleted_pruned_archived_never_admitted(self):
        for state in (InfluenceState.PRUNED,InfluenceState.ARCHIVED):
            m=self.old(); m.influence.state=state
            self.assertEqual(self.gate_at(m,Y25).action,GateAction.BLOCK)
        m=self.old(); m.governance.deletion_requested_at=Y26
        self.assertEqual(self.gate_at(m,Y25).action,GateAction.BLOCK)
        m=self.old(); self.store.put(m); self.store.delete("alice",m.memory_id)
        self.assertEqual(self.run_at(Y25).context.manifest.entries,())

    def test_time_replay_rejected_even_if_gate_field_forged(self):
        m=self.old(); gate=self.gate_at(m,Y25)
        for candidate in (gate,replace(gate,as_of=Y27)):
            with self.assertRaises(ContractViolation):
                self.builder.build(owner_id="alice",query=Q,as_of=Y27,candidates=(AuthorizedCandidate(m,candidate,1),))

    def test_interval_mutation_invalidates_auth(self):
        m=self.old(); g=self.gate_at(m,Y25)
        m.temporal_validity=TemporalValidity(Y24,Y27,True)
        with self.assertRaises(ContractViolation):
            self.builder.build(owner_id="alice",query=Q,as_of=Y25,candidates=(AuthorizedCandidate(m,g,1),))

    def test_timezone_equivalent_times_use_same_binding(self):
        m=self.old(); g=self.gate_at(m,"2024-12-31T21:00:00-03:00")
        result=self.builder.build(owner_id="alice",query=Q,as_of=Y25,candidates=(AuthorizedCandidate(m,g,1),))
        self.assertEqual(result.manifest.as_of,Y25)

    def test_invalid_intervals_rejected(self):
        for v in (TemporalValidity(Y26,Y24),TemporalValidity(Y24,Y24),TemporalValidity("2024-01-01"),TemporalValidity(Y24,None,True)):
            m=self.old(); m.temporal_validity=v
            with self.assertRaises(ContractViolation): m.validate()
        with self.assertRaises(ContractViolation): self.run_at("2025-01-01")

    def test_retention_fields_not_changed_by_query(self):
        m=self.old(); self.store.put(m); before=self.store.get("alice",m.memory_id).memory.to_dict()
        self.run_at(Y25)
        self.assertEqual(before,self.store.get("alice",m.memory_id).memory.to_dict())

    def test_temporal_consolidation_cannot_strip_scope(self):
        self.store.put(self.old()); self.store.put(self.new())
        with self.assertRaises(ContractViolation):
            SemanticConsolidationEngine(self.store,self.traces).consolidate(owner_id="alice",memory_ids=("eu_old","eu_new"))

    def test_legacy_maintenance_defers_temporal_claims(self):
        m1,m2=self.old(),self.new()
        self.store.put(m1); self.store.put(m2)
        claims=tuple(ClaimProjection(m.memory_id,"alice","Orion","valve",m.content,Y26) for m in (m1,m2))
        report=AsyncMaintenanceCycle(self.store,self.traces).run(owner_id="alice",claims=claims)
        self.assertEqual(report.conflicts,())
        self.assertEqual(self.traces.get(report.trace_id).inputs["temporal_claims_deferred"],["eu_old","eu_new"])
        self.assertEqual(self.store.get("alice","eu_old").memory.epistemic.grounding_status,GroundingStatus.STALE)

    def test_direct_legacy_reconciliation_rejects_temporal_claims(self):
        m1,m2=self.old(),self.new()
        self.store.put(m1); self.store.put(m2)
        claims=tuple(ClaimProjection(m.memory_id,"alice","Orion","valve",m.content,Y26) for m in (m1,m2))
        group=ContradictionDetector().detect(claims)[0]
        with self.assertRaises(ContractViolation):
            EpistemicReconciliationEngine(self.store,self.traces).reconcile(group)

if __name__=="__main__": unittest.main()
