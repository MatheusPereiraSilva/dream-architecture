from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum

from .contradiction import ClaimProjection, ConflictGroup
from .errors import ContractViolation
from .models import EpisodicUnitV3, GroundingStatus, InfluenceState, utc_now
from .store import InMemoryVersionedMemoryStore
from .trace import TraceStore


class ReconciliationStatus(StrEnum):
    PREFERRED_EVIDENCE = "PREFERRED_EVIDENCE"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True, slots=True)
class EvidenceScore:
    memory_id: str
    value: str
    score: float
    explanation: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    conflict_group_id: str
    status: ReconciliationStatus
    preferred_memory_id: str | None
    evidence: tuple[EvidenceScore, ...]
    trace_id: str


class EpistemicReconciliationEngine:
    """Ranks evidence; it never declares universal truth."""

    POLICY_VERSION = "reconciliation-reference-v0.3"

    def __init__(self, store: InMemoryVersionedMemoryStore, traces: TraceStore, *, decision_margin: float = 0.15, minimum_score: float = 0.55) -> None:
        self.store=store; self.traces=traces; self.decision_margin=decision_margin; self.minimum_score=minimum_score

    @staticmethod
    def _recency(observed_at: str, reference_time: str) -> float:
        try:
            dt=datetime.fromisoformat(observed_at.replace("Z","+00:00")); reference=datetime.fromisoformat(reference_time.replace("Z","+00:00")); days=max((reference-dt).total_seconds()/86400,0)
            return 1/(1+days/30)
        except ValueError: return 0.0

    def reconcile(self, group: ConflictGroup) -> ReconciliationResult:
        reference_time=max(claim.observed_at for claim in group.claims)
        scores: list[EvidenceScore]=[]
        for claim in group.claims:
            stored=self.store.get(group.owner_id,claim.memory_id)
            if stored is None: raise ContractViolation(f"missing conflict memory: {claim.memory_id}")
            m=stored.memory
            if m.temporal_validity is not None:
                raise ContractViolation("temporal reconciliation requires interval-aware conflict projection")
            integrity={"INTACT":1.0,"PARTIAL":.5,"LEGACY_UNVERIFIED":.2,"BROKEN":0}.get(m.provenance.integrity_status,0)
            recency=self._recency(claim.observed_at,reference_time)
            total=.40*m.epistemic.confidence+.35*m.epistemic.source_reliability+.15*integrity+.10*recency
            scores.append(EvidenceScore(m.memory_id,claim.value,round(total,6),(f"confidence={m.epistemic.confidence:.3f}",f"source_reliability={m.epistemic.source_reliability:.3f}",f"provenance={integrity:.3f}",f"recency={recency:.3f}")))
        scores.sort(key=lambda x:(-x.score,x.memory_id)); top=scores[0]; second=scores[1]
        preferred=top.memory_id if top.score>=self.minimum_score and top.score-second.score>=self.decision_margin else None
        status=ReconciliationStatus.PREFERRED_EVIDENCE if preferred else ReconciliationStatus.UNRESOLVED
        trace=self.traces.append("EpistemicReconciliationEngine",group.group_id,self.POLICY_VERSION,{"claim_ids":[x.memory_id for x in group.claims],"reference_time":reference_time,"evidence_scores":[{"memory_id":x.memory_id,"score":x.score} for x in scores]},{"status":status.value,"preferred_memory_id":preferred})
        return ReconciliationResult(group.group_id,status,preferred,tuple(scores),trace.trace_id)

    def apply_recalibration(self, group: ConflictGroup, result: ReconciliationResult) -> tuple[EpisodicUnitV3, ...]:
        updated=[]
        for claim in group.claims:
            existing=self.store.get(group.owner_id,claim.memory_id)
            if existing is None or existing.memory.temporal_validity is not None:
                raise ContractViolation("cannot recalibrate missing or temporally scoped conflict memory")
        for claim in group.claims:
            item=self.store.get(group.owner_id,claim.memory_id)
            if item is None: raise ContractViolation("conflict memory disappeared before recalibration")
            m=item.memory
            if result.preferred_memory_id == m.memory_id:
                m.epistemic.confidence=min(1.0,m.epistemic.confidence+.05); m.epistemic.contradiction_score=max(0,m.epistemic.contradiction_score-.10); m.epistemic.grounding_status=GroundingStatus.PARTIAL; m.influence.state=InfluenceState.LOW_INFLUENCE
            else:
                m.epistemic.contradiction_score=min(1.0,m.epistemic.contradiction_score+.30); m.epistemic.grounding_status=GroundingStatus.CONFLICTED; m.influence.state=InfluenceState.CONFLICTED
            m.updated_at=utc_now(); m.influence.score=0.0; m.influence.last_evaluated_at=None
            self.store.put(m); updated.append(m)
        return tuple(updated)
