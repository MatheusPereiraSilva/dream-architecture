from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).parents[1]/"src"))

from dream_v3 import AsyncMaintenanceCycle, ClaimProjection, InMemoryTraceStore, InMemoryVersionedMemoryStore, SemanticConsolidationEngine, migrate_v2


def legacy(mid,text):
    return {"id":mid,"user_id":"user_1","conversation_id":"conv_1","summary":text,"created_at":"2026-01-01T00:00:00Z","ttl_seconds":604800,"expires_at":None,"tier":"cold","access_count":0,"last_accessed_at":None,"opt_in":True}


store=InMemoryVersionedMemoryStore(); traces=InMemoryTraceStore()
for record in (legacy("eu_deadline_a","The deadline is August."),legacy("eu_deadline_b","The deadline is September."),legacy("eu_style_a","The user prefers concise APIs."),legacy("eu_style_b","The user prefers technical details after a short summary.")):
    store.put(migrate_v2(record,migrated_at="2026-07-19T00:00:00Z"))

claims=(
    ClaimProjection("eu_deadline_a","user_1","project deadline","month","August","2026-06-01T00:00:00Z"),
    ClaimProjection("eu_deadline_b","user_1","project deadline","month","September","2026-07-01T00:00:00Z"),
)
report=AsyncMaintenanceCycle(store,traces).run(owner_id="user_1",claims=claims,apply_recalibration=False)
print("Conflicts:",[g.group_id for g in report.conflicts])
print("Reconciliation:",[(r.status.value,r.preferred_memory_id) for r in report.reconciliations])
print("Pruning recommendations:",[(p.memory_id,p.recommendation.value) for p in report.pruning])

abstraction=SemanticConsolidationEngine(store,traces).consolidate(owner_id="user_1",memory_ids=("eu_style_a","eu_style_b"))
print("Abstraction:",abstraction.abstraction.memory_id)
print("Derived from:",abstraction.source_ids)
print("Trace chain valid:",traces.verify_chain())
