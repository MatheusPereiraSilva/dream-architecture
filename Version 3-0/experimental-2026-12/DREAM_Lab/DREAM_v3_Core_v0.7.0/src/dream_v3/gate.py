from dataclasses import asdict
from hashlib import sha256

from .errors import ContractViolation
from .models import EpisodicUnitV3, GateAction, GateDecision, GroundingStatus, InfluenceDecision, InfluenceState, normalize_instant
from .policy import InfluencePolicyConfig
from .trace import TraceStore


class HygieneGate:
    TEMPORAL_POLICY_VERSION = "temporal-influence-v0.1"

    def __init__(self, trace_store: TraceStore, config: InfluencePolicyConfig | None = None) -> None:
        self.trace_store = trace_store; self.config = config or InfluencePolicyConfig(); self.config.validate()

    def decide(self, memory: EpisodicUnitV3, influence: InfluenceDecision, *, query: str | None = None, as_of: str | None = None) -> GateDecision:
        memory.validate(); reasons: list[str] = []
        as_of = normalize_instant(as_of)
        validity = memory.temporal_validity
        historical = bool(validity and as_of and validity.superseded_only
                          and validity.contains(as_of) and memory.provenance.integrity_status == "INTACT"
                          and memory.provenance.source_anchors)
        digest = memory.authorization_digest()
        if influence.memory_digest != digest or influence.policy_version != self.config.version:
            raise ContractViolation("influence decision does not match the current memory/policy")
        if memory.governance.deletion_requested_at or memory.influence.state in {InfluenceState.PRUNED, InfluenceState.ARCHIVED}:
            action=GateAction.BLOCK; reasons.append("DELETION_OR_PRUNED_OR_ARCHIVED")
        elif memory.provenance.integrity_status == "BROKEN":
            action=GateAction.BLOCK; reasons.append("BROKEN_LINEAGE")
        elif memory.influence.state is InfluenceState.QUARANTINED:
            action=GateAction.QUARANTINE; reasons.append("PERSISTENT_QUARANTINE")
        elif memory.epistemic.contradiction_score >= self.config.quarantine_contradiction_threshold:
            action=GateAction.QUARANTINE; reasons.append("CONTRADICTION_THRESHOLD")
        elif validity is not None and (as_of is None or not validity.contains(as_of)):
            action=GateAction.LOW_INFLUENCE; reasons.append("MISSING_TEMPORAL_SCOPE" if as_of is None else "OUTSIDE_VALID_TIME")
        elif memory.epistemic.grounding_status is GroundingStatus.CONFLICTED:
            action=GateAction.ARBITRATE; reasons.append("CONFLICTED_GROUNDING")
        elif memory.epistemic.grounding_status is GroundingStatus.STALE and not historical:
            action=GateAction.LOW_INFLUENCE; reasons.append("STALE_REQUIRES_RECALIBRATION")
        elif influence.features.provenance_integrity < self.config.min_provenance_for_allow:
            action=GateAction.ALLOW_AS_UNCERTAIN if influence.score >= self.config.uncertain_threshold else GateAction.LOW_INFLUENCE; reasons.append("WEAK_PROVENANCE")
        elif influence.score >= self.config.allow_threshold and influence.features.uncertainty <= self.config.max_uncertainty_for_allow:
            action=GateAction.ALLOW; reasons.append("ALLOW_THRESHOLD")
        elif influence.score >= self.config.uncertain_threshold:
            action=GateAction.ALLOW_AS_UNCERTAIN; reasons.append("UNCERTAIN_RANGE")
        else:
            action=GateAction.LOW_INFLUENCE; reasons.append("BELOW_INFLUENCE_THRESHOLD")

        if memory.epistemic.grounding_status is GroundingStatus.STALE and historical:
            reasons.append("HISTORICAL_SUPERSESSION_SCOPE")
        query_digest = sha256(query.encode("utf-8")).hexdigest() if query is not None else None
        trace=self.trace_store.append("HygieneGate", memory.memory_id, self.config.version,
            {"influence_score": influence.score, "features": asdict(influence.features),
             "state": memory.influence.state.value, "owner_id": memory.scope.owner_id,
             "memory_digest": digest, "query_digest": query_digest, "as_of": as_of,
             "temporal_policy_version": self.TEMPORAL_POLICY_VERSION,
             "temporal_validity": asdict(validity) if validity else None},
            {"action": action.value, "reason_codes": reasons})
        return GateDecision(action, memory.memory_id, influence.score, tuple(reasons), trace.trace_id, digest, query_digest, as_of)
