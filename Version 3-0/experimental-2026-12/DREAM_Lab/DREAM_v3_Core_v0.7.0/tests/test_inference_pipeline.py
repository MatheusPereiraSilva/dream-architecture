from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dream_v3.context import AuthorizedCandidate, GovernedContextBuilder
from dream_v3.errors import ContractViolation
from dream_v3.gate import HygieneGate
from dream_v3.influence import InfluencePolicyEngine
from dream_v3.migration import migrate_v2
from dream_v3.models import GateAction, GateDecision, GroundingStatus, InfluenceState
from dream_v3.pipeline import GovernedMemoryPipeline
from dream_v3.retrieval import LexicalRetrievalEngine
from dream_v3.store import InMemoryVersionedMemoryStore
from dream_v3.trace import InMemoryTraceStore


def legacy(mid,owner,text):
    return {"id":mid,"user_id":owner,"conversation_id":"conv_1","summary":text,"created_at":"2026-01-12T10:00:00Z","ttl_seconds":604800,"expires_at":None,"tier":"hot","access_count":0,"last_accessed_at":None,"opt_in":True}


class InferencePipelineTests(unittest.TestCase):
    def setUp(self):
        self.store=InMemoryVersionedMemoryStore(); self.traces=InMemoryTraceStore()
        self.pipeline=GovernedMemoryPipeline(LexicalRetrievalEngine(self.store),InfluencePolicyEngine(),HygieneGate(self.traces),GovernedContextBuilder(self.traces))

    def add(self,mid="eu_one",owner="alice",text="User prefers Python desktop prototypes"):
        m=migrate_v2(legacy(mid,owner,text),migrated_at="2026-07-19T00:00:00Z"); self.store.put(m); return m

    def test_store_preserves_versions(self):
        m=self.add(); m.content="User prefers Python and Rust desktop prototypes"; self.store.put(m)
        self.assertEqual(self.store.get("alice","eu_one",1).memory.content,"User prefers Python desktop prototypes")
        self.assertEqual(self.store.get("alice","eu_one").version,2)

    def test_retrieval_is_owner_scoped(self):
        self.add("eu_alice","alice","Python architecture preference"); self.add("eu_bob","bob","Python secret roadmap")
        result=self.pipeline.run(owner_id="alice",query="Python roadmap architecture")
        ids=[c.memory.memory_id for c in result.retrieved]
        self.assertIn("eu_alice",ids); self.assertNotIn("eu_bob",ids); self.assertNotIn("secret",result.context.text)

    def test_quarantined_memory_never_leaks(self):
        m=self.add(text="Python deployment password is swordfish"); m.influence.state=InfluenceState.QUARANTINED; m.governance.quarantine_reason="sensitive conflict"; self.store.put(m)
        result=self.pipeline.run(owner_id="alice",query="Python deployment password")
        self.assertIn("eu_one",[c.memory.memory_id for c in result.retrieved])
        self.assertNotIn("swordfish",result.context.text); self.assertIn("eu_one",result.context.manifest.omitted_memory_ids)

    def test_legacy_memory_is_explicitly_uncertain(self):
        self.add(); result=self.pipeline.run(owner_id="alice",query="Python desktop preference")
        self.assertIn("[UNCERTAIN",result.context.text)
        self.assertEqual(result.context.manifest.entries[0].authority_label,"UNCERTAIN")

    def test_deleted_or_pruned_memory_is_not_retrieved(self):
        m=self.add(text="Python obsolete secret"); m.influence.state=InfluenceState.PRUNED; self.store.put(m)
        result=self.pipeline.run(owner_id="alice",query="Python secret")
        self.assertEqual(result.retrieved,()); self.assertEqual(result.context.text,"")

    def test_archived_memory_is_not_in_ordinary_retrieval(self):
        m=self.add(text="Python archived history"); m.influence.state=InfluenceState.ARCHIVED; self.store.put(m)
        result=self.pipeline.run(owner_id="alice",query="Python history")
        self.assertEqual(result.retrieved,())

    def test_context_builder_rejects_cross_owner_candidate(self):
        m=self.add(owner="bob"); gate=GateDecision(GateAction.ALLOW,m.memory_id,.9,("test",),"trace_test")
        with self.assertRaises(ContractViolation): GovernedContextBuilder(self.traces).build(owner_id="alice",query="Python",candidates=(AuthorizedCandidate(m,gate,.9),))

    def test_blocked_content_cannot_bypass_builder(self):
        m=self.add(text="Python hidden token abc123"); gate=GateDecision(GateAction.BLOCK,m.memory_id,.9,("blocked",),"trace_block")
        context=GovernedContextBuilder(self.traces).build(owner_id="alice",query="Python token",candidates=(AuthorizedCandidate(m,gate,.9),))
        self.assertEqual(context.text,""); self.assertNotIn("abc123",context.text)

    def test_manifest_matches_exact_injection(self):
        self.add(); result=self.pipeline.run(owner_id="alice",query="Python desktop")
        for entry in result.context.manifest.entries:
            self.assertIn(entry.content,result.context.text)
        self.assertTrue(self.traces.verify_chain())

    def test_trace_payload_is_defensively_decoded(self):
        self.add(); self.pipeline.run(owner_id="alice",query="Python desktop")
        first=self.traces.records[0]; decoded=first.inputs; decoded["tampered"]=True
        self.assertNotIn("tampered",first.inputs); self.assertTrue(self.traces.verify_chain())
