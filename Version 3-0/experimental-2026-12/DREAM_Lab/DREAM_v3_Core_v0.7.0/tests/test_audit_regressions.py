"""Regression tests derived from the 2026-12-17 exploratory audit."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dream_v3.context import AuthorizedCandidate, GovernedContextBuilder
from dream_v3.consolidation import SemanticConsolidationEngine
from dream_v3.errors import ContractViolation
from dream_v3.gate import HygieneGate
from dream_v3.influence import InfluencePolicyEngine
from dream_v3.migration import migrate_v2
from dream_v3.models import GateAction, GroundingStatus, InfluenceState, SourceAnchor
from dream_v3.pipeline import GovernedMemoryPipeline
from dream_v3.retrieval import LexicalRetrievalEngine
from dream_v3.store import InMemoryVersionedMemoryStore
from dream_v3.trace import InMemoryTraceStore


def memory(mid="eu_example", content="Orion requires ceramic valves", owner="alice"):
    m = migrate_v2(dict(id=mid, user_id=owner, summary=content,
        created_at="2026-01-01T00:00:00Z", ttl_seconds=604800, tier="hot", opt_in=True))
    m.epistemic.confidence = .99
    m.epistemic.source_reliability = .99
    m.epistemic.uncertainty = .01
    m.epistemic.grounding_status = GroundingStatus.GROUNDED
    m.influence.state = InfluenceState.ACTIVE
    m.provenance.integrity_status = "INTACT"
    m.provenance.source_anchors = [SourceAnchor("fixture:" + mid)]
    return m


class AuditRegressions(unittest.TestCase):
    def setUp(self):
        self.store = InMemoryVersionedMemoryStore()
        self.traces = InMemoryTraceStore()
        self.engine = InfluencePolicyEngine()
        self.gate = HygieneGate(self.traces)
        self.builder = GovernedContextBuilder(self.traces)
        self.pipeline = GovernedMemoryPipeline(
            LexicalRetrievalEngine(self.store), self.engine, self.gate, self.builder)
        self.query = "Orion ceramic valves"

    def authorize(self, m):
        return self.gate.decide(m, self.engine.evaluate(m, salience=1, temporal_relevance=.5), query=self.query)

    def build(self, m, gate, query=None):
        return self.builder.build(owner_id="alice", query=self.query if query is None else query,
            candidates=(AuthorizedCandidate(m, gate, 1),))

    def test_delete_parent_and_transitive_descendants_all_versions_owner_scoped(self):
        a = memory("eu_a", "Orion fictional code ZEBRA902")
        b = memory("eu_b")
        c = memory("eu_c", "Orion packaging")
        other = memory("eu_a", "Other owner", "bob")
        for m in (a,b,c,other): self.store.put(m)
        engine = SemanticConsolidationEngine(self.store, self.traces)
        child = engine.consolidate(owner_id="alice", memory_ids=(a.memory_id,b.memory_id)).abstraction
        grandchild = engine.consolidate(owner_id="alice", memory_ids=(child.memory_id,c.memory_id)).abstraction
        self.store.put(child)
        self.store.delete("alice", a.memory_id)
        for m in (a, child, grandchild):
            self.assertIsNone(self.store.get("alice",m.memory_id))
            self.assertIsNone(self.store.get("alice",m.memory_id,1))
            with self.assertRaises(ContractViolation): self.store.put(m)
        self.assertIsNotNone(self.store.get("alice",b.memory_id))
        self.assertIsNotNone(self.store.get("bob",a.memory_id))
        self.assertNotIn("ZEBRA902", self.pipeline.run(owner_id="alice",query="Orion ZEBRA902").context.text)

    def test_deletion_request_cascades(self):
        a,b=memory("eu_a"),memory("eu_b","Orion other")
        for m in (a,b): self.store.put(m)
        child=SemanticConsolidationEngine(self.store,self.traces).consolidate(owner_id="alice",memory_ids=(a.memory_id,b.memory_id)).abstraction
        a.governance.deletion_requested_at="2026-12-17T00:00:00Z"
        self.assertIsNone(self.store.put(a))
        self.assertIsNone(self.store.get("alice",child.memory_id))

    def test_cascade_follows_historical_dependencies(self):
        a,b=memory("eu_a"),memory("eu_b","Orion other")
        for m in (a,b): self.store.put(m)
        child=SemanticConsolidationEngine(self.store,self.traces).consolidate(owner_id="alice",memory_ids=(a.memory_id,b.memory_id)).abstraction
        child.provenance.derived_from=[b.memory_id]
        child.provenance.compression_lineage=[]
        self.store.put(child)
        self.store.delete("alice",a.memory_id)
        self.assertIsNone(self.store.get("alice",child.memory_id,2))

    def test_broken_lineage_veto_over_correlated_states(self):
        for grounding,state in [(GroundingStatus.CONFLICTED,InfluenceState.CONFLICTED),
            (GroundingStatus.STALE,InfluenceState.LOW_INFLUENCE),
            (GroundingStatus.GROUNDED,InfluenceState.ACTIVE)]:
            with self.subTest(grounding=grounding):
                m=memory()
                m.epistemic.grounding_status=grounding
                m.influence.state=state
                m.provenance.integrity_status="BROKEN"
                d=self.authorize(m)
                self.assertEqual(d.action,GateAction.BLOCK)
                self.assertFalse(self.build(m,d).manifest.entries)

    def test_valid_query_bound_authorization(self):
        m=memory()
        self.assertTrue(self.build(m,self.authorize(m)).manifest.entries)

    def test_content_mutation_invalidates_authorization(self):
        m=memory(); d=self.authorize(m)
        m.content="Unreviewed replacement text"
        with self.assertRaises(ContractViolation): self.build(m,d)

    def test_metadata_mutation_invalidates_authorization(self):
        m=memory(); d=self.authorize(m)
        m.epistemic.source_reliability=.15
        with self.assertRaises(ContractViolation): self.build(m,d)

    def test_stale_influence_decision_invalidated_before_gate(self):
        m=memory(); score=self.engine.evaluate(m,salience=1,temporal_relevance=.5)
        m.epistemic.confidence=.1
        with self.assertRaises(ContractViolation): self.gate.decide(m,score,query=self.query)

    def test_query_replay_rejected(self):
        m=memory(); d=self.authorize(m)
        with self.assertRaises(ContractViolation): self.build(m,d,query="Different query")

    def test_forged_trace_or_decision_rejected(self):
        m=memory();d=self.authorize(m)
        for modified in (replace(d,trace_id="fake"),replace(d,influence_score=.12),
            replace(d,reason_codes=("FORGED",))):
            with self.assertRaises(ContractViolation): self.build(m,modified)

    def test_trace_body_tampering_rejected(self):
        m=memory();d=self.authorize(m)
        self.traces._records[-1]=replace(self.traces.records[-1],decision_json="{}")
        with self.assertRaises(ContractViolation): self.build(m,d)

    def test_retrieval_backfills_after_quarantine_and_respects_admitted_limit(self):
        good=memory("eu_critical","Orion shipment requires protective packaging")
        good2=memory("eu_other","Orion shipment uses another container")
        self.store.put(good);self.store.put(good2)
        for i in range(11):
            m=memory(f"eu_noise_{i:02}","Orion shipment")
            m.influence.state=InfluenceState.QUARANTINED
            m.governance.quarantine_reason="synthetic noise"
            self.store.put(m)
        r=self.pipeline.run(owner_id="alice",query="Orion shipment",limit=1)
        self.assertEqual(len(r.context.manifest.entries),1)
        self.assertIn(r.context.manifest.entries[0].memory_id,{good.memory_id,good2.memory_id})
        self.assertEqual(len(r.retrieved),12)
        self.assertEqual(len(r.context.manifest.omitted_memory_ids),11)

    def test_zero_limit_no_retrieval(self):
        self.store.put(memory())
        r=self.pipeline.run(owner_id="alice",query=self.query,limit=0)
        self.assertFalse(r.retrieved)
        self.assertFalse(r.context.manifest.entries)

if __name__=="__main__": unittest.main()
