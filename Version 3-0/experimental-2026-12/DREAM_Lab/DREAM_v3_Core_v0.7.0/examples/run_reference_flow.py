from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from dream_v3 import (
    GovernedContextBuilder, GovernedMemoryPipeline, HygieneGate,
    InfluencePolicyEngine, InMemoryTraceStore, InMemoryVersionedMemoryStore,
    LexicalRetrievalEngine, migrate_v2,
)

legacy = {
    "id": "eu_demo_001", "user_id": "user_1", "conversation_id": "conv_1",
    "summary": "User prefers Python for desktop prototypes.",
    "created_at": "2026-01-12T10:00:00Z", "ttl_seconds": 2419200,
    "expires_at": "2026-02-09T10:00:00Z", "tier": "cold",
    "access_count": 2, "last_accessed_at": "2026-01-20T10:00:00Z", "opt_in": True,
}

memory = migrate_v2(legacy, migrated_at="2026-07-19T00:00:00Z")
engine = InfluencePolicyEngine()
influence = engine.evaluate(memory, salience=0.8, temporal_relevance=0.4)
traces = InMemoryTraceStore()
decision = HygieneGate(traces).decide(memory, influence)

print("Influence:", influence.score)
print("Gate action:", decision.action.value)
print("Reason:", ", ".join(decision.reason_codes))
print("Trace:", decision.trace_id)
print("Trace chain valid:", traces.verify_chain())

store = InMemoryVersionedMemoryStore()
store.put(memory)
pipeline = GovernedMemoryPipeline(
    LexicalRetrievalEngine(store), engine, HygieneGate(traces),
    GovernedContextBuilder(traces),
)
result = pipeline.run(owner_id="user_1", query="Python desktop preference")
print("Retrieved candidates:", len(result.retrieved))
print("Governed context:\n", result.context.text)
print("Injected IDs:", [e.memory_id for e in result.context.manifest.entries])
