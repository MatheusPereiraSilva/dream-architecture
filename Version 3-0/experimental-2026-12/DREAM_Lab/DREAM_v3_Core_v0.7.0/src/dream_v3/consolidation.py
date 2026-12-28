from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Protocol

from .errors import ContractViolation
from .models import *
from .store import InMemoryVersionedMemoryStore
from .trace import TraceStore


class AbstractionComposer(Protocol):
    def compose(self, memories: tuple[EpisodicUnitV3, ...]) -> str: ...


class ExtractiveAbstractionComposer:
    """Transparent baseline; replace behind this interface for evaluation."""
    def compose(self, memories: tuple[EpisodicUnitV3, ...]) -> str:
        unique=[]
        for m in memories:
            text=" ".join(m.content.split())
            if text not in unique: unique.append(text)
        return " | ".join(unique)


@dataclass(frozen=True, slots=True)
class ConsolidationResult:
    abstraction: EpisodicUnitV3
    source_ids: tuple[str, ...]
    trace_id: str


class SemanticConsolidationEngine:
    POLICY_VERSION="consolidation-reference-v0.3"

    def __init__(self, store: InMemoryVersionedMemoryStore, traces: TraceStore, composer: AbstractionComposer | None=None) -> None:
        self.store=store; self.traces=traces; self.composer=composer or ExtractiveAbstractionComposer()

    def consolidate(self, *, owner_id: str, memory_ids: tuple[str, ...]) -> ConsolidationResult:
        ids=tuple(sorted(set(memory_ids)))
        if len(ids)<2: raise ContractViolation("consolidation requires at least two unique memories")
        memories=[]
        for mid in ids:
            item=self.store.get(owner_id,mid)
            if item is None: raise ContractViolation(f"memory not found: {mid}")
            m=item.memory
            if m.temporal_validity is not None:
                raise ContractViolation("temporal consolidation requires explicit interval-aware composer")
            if (m.governance.deletion_requested_at
                or m.provenance.integrity_status == "BROKEN"
                or m.influence.state in {InfluenceState.QUARANTINED,InfluenceState.CONFLICTED,InfluenceState.PRUNED}):
                raise ContractViolation(f"unsafe source for consolidation: {mid}")
            memories.append(m)
        memories=tuple(memories); content=self.composer.compose(memories).strip()
        if not content: raise ContractViolation("composer produced empty abstraction")
        digest=sha256((owner_id+"|"+"|".join(ids)+"|"+content).encode()).hexdigest()[:24]; now=utc_now()
        abstraction=EpisodicUnitV3(
            memory_id=f"eu_abs_{digest}",scope=Scope(owner_id),content=content,representation_layer=RepresentationLayer.SEMANTIC_ABSTRACTION,epistemic_type=EpistemicType.INFERENCE,created_at=now,updated_at=None,
            retention=RetentionMetadata(max(m.retention.ttl_seconds for m in memories),None,StorageTier.COLD,0,"arm-v3.0.0"),
            epistemic=EpistemicMetadata(min(m.epistemic.confidence for m in memories),max(m.epistemic.uncertainty for m in memories),max(m.epistemic.contradiction_score for m in memories),min(m.epistemic.source_reliability for m in memories),GroundingStatus.PARTIAL,None),
            influence=InfluenceMetadata(0.0,InfluenceState.LOW_INFLUENCE,[],"influence-v3.0.0",None),
            provenance=Provenance("DERIVED_ABSTRACTION",[],list(ids),[LineageStep("CONSOLIDATE",self.POLICY_VERSION,now,list(ids))],"INTACT"),
            governance=Governance(all(m.governance.user_opt_in for m in memories),min(m.governance.opt_in_at for m in memories),decision_trace_id=None)
        )
        abstraction.validate()
        trace=self.traces.append("SemanticConsolidationEngine",abstraction.memory_id,self.POLICY_VERSION,{"source_ids":list(ids)},{"abstraction_id":abstraction.memory_id,"content_length":len(content)})
        abstraction.governance.decision_trace_id=trace.trace_id; self.store.put(abstraction)
        return ConsolidationResult(abstraction,ids,trace.trace_id)
