from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
from enum import StrEnum
from typing import Any

from .errors import ContractViolation


class RepresentationLayer(StrEnum):
    EPISODIC_TRACE = "EPISODIC_TRACE"
    SEMANTIC_ABSTRACTION = "SEMANTIC_ABSTRACTION"
    WORKING_BUFFER = "WORKING_BUFFER"


class EpistemicType(StrEnum):
    OBSERVATION = "OBSERVATION"
    USER_PREFERENCE = "USER_PREFERENCE"
    CLAIM = "CLAIM"
    INFERENCE = "INFERENCE"
    INSTRUCTION = "INSTRUCTION"
    CORRECTION = "CORRECTION"


class GroundingStatus(StrEnum):
    GROUNDED = "GROUNDED"
    PARTIAL = "PARTIAL"
    UNVERIFIED = "UNVERIFIED"
    CONFLICTED = "CONFLICTED"
    STALE = "STALE"


class InfluenceState(StrEnum):
    ACTIVE = "ACTIVE"
    LOW_INFLUENCE = "LOW_INFLUENCE"
    CONFLICTED = "CONFLICTED"
    QUARANTINED = "QUARANTINED"
    DORMANT = "DORMANT"
    ARCHIVED = "ARCHIVED"
    PRUNED = "PRUNED"


class StorageTier(StrEnum):
    HOT = "HOT"
    COLD = "COLD"
    ARCHIVE = "ARCHIVE"


class GateAction(StrEnum):
    ALLOW = "ALLOW"
    ALLOW_AS_UNCERTAIN = "ALLOW_AS_UNCERTAIN"
    ARBITRATE = "ARBITRATE"
    LOW_INFLUENCE = "LOW_INFLUENCE"
    QUARANTINE = "QUARANTINE"
    BLOCK = "BLOCK"
    RECALIBRATE = "RECALIBRATE"
    CONSOLIDATE = "CONSOLIDATE"


class FeedbackEventType(StrEnum):
    RETRIEVED = "RETRIEVED"
    INJECTED = "INJECTED"
    USED = "USED"
    CONFIRMED = "CONFIRMED"
    CORRECTED = "CORRECTED"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def score(value: float, field_name: str) -> float:
    value = float(value)
    if not 0.0 <= value <= 1.0:
        raise ContractViolation(f"{field_name} must be between 0 and 1")
    return value


def normalize_instant(value: str | None) -> str | None:
    """Canonical UTC instant. Never silently interpret a naive/local timestamp."""
    if value is None:
        return None
    try:
        if not isinstance(value, str): raise ValueError("expected ISO string")
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.utcoffset() is None: raise ValueError("timezone required")
        return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (ValueError, OverflowError, TypeError) as exc:
        raise ContractViolation("expected a timezone-aware ISO-8601 instant") from exc


@dataclass(frozen=True, slots=True)
class TemporalValidity:
    """Valid time of the claim, NOT storage expiry or observation timestamp.
    A verified supersession means STALE is caused solely by a later change,
    rather than loss of evidence. Set only after evidence validation upstream.
    """
    valid_from: str
    valid_until: str | None = None
    superseded_only: bool = False

    def validate(self) -> None:
        start = normalize_instant(self.valid_from); end = normalize_instant(self.valid_until)
        if start is None: raise ContractViolation("valid_from is required")
        if end is not None and datetime.fromisoformat(end) <= datetime.fromisoformat(start):
            raise ContractViolation("valid_until must be strictly after valid_from")
        if type(self.superseded_only) is not bool: raise ContractViolation("superseded_only must be boolean")
        if self.superseded_only and end is None:
            raise ContractViolation("verified supersession requires a closed interval")

    def contains(self, as_of: str) -> bool:
        self.validate()
        point = normalize_instant(as_of)
        if point is None: return False
        dt = datetime.fromisoformat(point)
        start = datetime.fromisoformat(normalize_instant(self.valid_from))
        end = normalize_instant(self.valid_until)
        return start <= dt and (end is None or dt < datetime.fromisoformat(end))


@dataclass(slots=True)
class Scope:
    owner_id: str
    tenant_id: str | None = None
    conversation_id: str | None = None

    def validate(self) -> None:
        if not self.owner_id.strip():
            raise ContractViolation("scope.owner_id is required")


@dataclass(slots=True)
class RetentionMetadata:
    ttl_seconds: int
    expires_at: str | None
    tier: StorageTier
    meaningful_revisits: int
    policy_version: str
    last_meaningful_revisit_at: str | None = None

    def validate(self) -> None:
        if self.ttl_seconds < 0 or self.meaningful_revisits < 0:
            raise ContractViolation("retention values cannot be negative")
        if not self.policy_version:
            raise ContractViolation("retention.policy_version is required")


@dataclass(slots=True)
class EpistemicMetadata:
    confidence: float
    uncertainty: float
    contradiction_score: float
    source_reliability: float
    grounding_status: GroundingStatus
    last_verified_at: str | None = None

    def validate(self) -> None:
        for key in ("confidence", "uncertainty", "contradiction_score", "source_reliability"):
            setattr(self, key, score(getattr(self, key), f"epistemic.{key}"))


@dataclass(slots=True)
class InfluenceMetadata:
    score: float
    state: InfluenceState
    scope_tags: list[str]
    policy_version: str
    last_evaluated_at: str | None = None

    def validate(self) -> None:
        self.score = score(self.score, "influence.score")
        if not self.policy_version:
            raise ContractViolation("influence.policy_version is required")
        if len(set(self.scope_tags)) != len(self.scope_tags):
            raise ContractViolation("influence.scope_tags must be unique")


@dataclass(slots=True)
class SourceAnchor:
    source_id: str
    locator: str | None = None
    checksum: str | None = None


@dataclass(slots=True)
class LineageStep:
    operation: str
    policy_version: str
    timestamp: str
    input_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Provenance:
    source_type: str
    source_anchors: list[SourceAnchor]
    derived_from: list[str]
    compression_lineage: list[LineageStep]
    integrity_status: str


@dataclass(slots=True)
class Governance:
    user_opt_in: bool
    opt_in_at: str
    user_locked: bool = False
    quarantine_reason: str | None = None
    decision_trace_id: str | None = None
    deletion_requested_at: str | None = None


@dataclass(slots=True)
class EpisodicUnitV3:
    memory_id: str
    scope: Scope
    content: str
    representation_layer: RepresentationLayer
    epistemic_type: EpistemicType
    created_at: str
    retention: RetentionMetadata
    epistemic: EpistemicMetadata
    influence: InfluenceMetadata
    provenance: Provenance
    governance: Governance
    updated_at: str | None = None
    schema_version: str = "3.0"
    temporal_validity: TemporalValidity | None = None

    def validate(self) -> None:
        if self.schema_version != "3.0":
            raise ContractViolation("schema_version must be 3.0")
        if not self.memory_id.startswith("eu_") or not self.content.strip():
            raise ContractViolation("memory_id and content are required")
        if not self.governance.user_opt_in:
            raise ContractViolation("persistent memory requires explicit opt-in")
        self.scope.validate(); self.retention.validate(); self.epistemic.validate(); self.influence.validate()
        if self.temporal_validity is not None: self.temporal_validity.validate()
        if self.representation_layer is RepresentationLayer.SEMANTIC_ABSTRACTION and not self.provenance.derived_from:
            raise ContractViolation("semantic abstractions require derived_from lineage")
        if self.influence.state is InfluenceState.QUARANTINED and not self.governance.quarantine_reason:
            raise ContractViolation("quarantined memory requires a reason")
        if self.epistemic.grounding_status is GroundingStatus.CONFLICTED and self.influence.state not in {
            InfluenceState.CONFLICTED, InfluenceState.QUARANTINED, InfluenceState.LOW_INFLUENCE
        }:
            raise ContractViolation("conflicted memory cannot remain normally active")

    def to_dict(self) -> dict[str, Any]:
        self.validate()

        def normalize(value: Any) -> Any:
            if isinstance(value, StrEnum): return value.value
            if isinstance(value, dict): return {k: normalize(v) for k, v in value.items()}
            if isinstance(value, list): return [normalize(v) for v in value]
            return value

        return normalize(asdict(self))

    def authorization_digest(self) -> str:
        """Hash the complete validated snapshot (including content and governance)."""
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        return sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class InfluenceFeatures:
    confidence: float
    source_reliability: float
    provenance_integrity: float
    temporal_relevance: float
    salience: float
    uncertainty: float
    contradiction: float


@dataclass(frozen=True, slots=True)
class InfluenceDecision:
    score: float
    features: InfluenceFeatures
    policy_version: str
    explanation: tuple[str, ...]
    memory_digest: str | None = None


@dataclass(frozen=True, slots=True)
class GateDecision:
    action: GateAction
    memory_id: str
    influence_score: float
    reason_codes: tuple[str, ...]
    trace_id: str
    memory_digest: str | None = None
    query_digest: str | None = None
    as_of: str | None = None

