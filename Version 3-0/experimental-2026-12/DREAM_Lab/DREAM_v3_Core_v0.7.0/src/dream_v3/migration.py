from datetime import datetime, timezone
from typing import Any

from .errors import ContractViolation
from .models import *


MIGRATION_POLICY = "migration-v2-to-v3.0.0"


def migrate_v2(record: dict[str, Any], *, migrated_at: str | None = None) -> EpisodicUnitV3:
    if not record.get("opt_in"):
        raise ContractViolation("v2 record without opt-in cannot be persisted as v3")
    migrated_at = migrated_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    content = record.get("summary") or record.get("content")
    if not content: raise ContractViolation("v2 record has no summary/content")
    tier = StorageTier(str(record.get("tier", "cold")).upper())
    eu = EpisodicUnitV3(
        memory_id=record["id"], scope=Scope(record["user_id"], conversation_id=record.get("conversation_id")), content=content,
        representation_layer=RepresentationLayer.EPISODIC_TRACE, epistemic_type=EpistemicType.USER_PREFERENCE if "prefer" in content.lower() else EpistemicType.CLAIM,
        created_at=record["created_at"], updated_at=None,
        retention=RetentionMetadata(int(record.get("ttl_seconds",0)), record.get("expires_at"), tier, int(record.get("access_count",0)), MIGRATION_POLICY, record.get("last_accessed_at")),
        epistemic=EpistemicMetadata(0.5,0.5,0.0,0.5,GroundingStatus.UNVERIFIED,None),
        influence=InfluenceMetadata(0.0,InfluenceState.DORMANT,[],MIGRATION_POLICY,None),
        provenance=Provenance("LEGACY_V2",[],[],[LineageStep("MIGRATE_V2",MIGRATION_POLICY,migrated_at,[record["id"]])],"LEGACY_UNVERIFIED"),
        governance=Governance(True,record["created_at"],decision_trace_id=f"trace_migration_{record['id'].removeprefix('eu_')}")
    )
    eu.validate(); return eu

