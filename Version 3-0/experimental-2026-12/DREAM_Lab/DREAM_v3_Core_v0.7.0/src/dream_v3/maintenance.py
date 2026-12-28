from __future__ import annotations

from dataclasses import dataclass

from .contradiction import ClaimProjection, ConflictGroup, ContradictionDetector
from .pruning import PruningAnalysis, PruningCandidateAnalyzer
from .reconciliation import EpistemicReconciliationEngine, ReconciliationResult
from .store import InMemoryVersionedMemoryStore
from .trace import TraceStore


@dataclass(frozen=True, slots=True)
class MaintenanceReport:
    owner_id: str
    conflicts: tuple[ConflictGroup, ...]
    reconciliations: tuple[ReconciliationResult, ...]
    pruning: tuple[PruningAnalysis, ...]
    trace_id: str


class AsyncMaintenanceCycle:
    POLICY_VERSION="maintenance-reference-v0.3"

    def __init__(self, store: InMemoryVersionedMemoryStore, traces: TraceStore) -> None:
        self.store=store; self.traces=traces; self.detector=ContradictionDetector(); self.reconciliation=EpistemicReconciliationEngine(store,traces); self.pruning=PruningCandidateAnalyzer(store)

    def run(self, *, owner_id: str, claims: tuple[ClaimProjection, ...], utility: dict[str,float] | None=None, redundancy: dict[str,float] | None=None, apply_recalibration: bool=True) -> MaintenanceReport:
        utility=utility or {}; redundancy=redundancy or {}
        scoped=tuple(c for c in claims if c.owner_id==owner_id)
        # Legacy conflict projection has no valid-time semantics. Defer scoped
        # claims, rather than treating different historical values as contradictions.
        deferred=[]; eligible=[]
        for claim in scoped:
            item=self.store.get(owner_id,claim.memory_id)
            if item is not None and item.memory.temporal_validity is not None:
                deferred.append(claim.memory_id)
            else: eligible.append(claim)
        conflicts=self.detector.detect(tuple(eligible)); reconciliations=[]
        for group in conflicts:
            result=self.reconciliation.reconcile(group); reconciliations.append(result)
            if apply_recalibration: self.reconciliation.apply_recalibration(group,result)
        analyses=[]
        for item in self.store.list_latest(owner_id): analyses.append(self.pruning.analyze(item.memory,marginal_utility=utility.get(item.memory.memory_id,.5),redundancy=redundancy.get(item.memory.memory_id,0)))
        analyses.sort(key=lambda x:x.memory_id)
        trace=self.traces.append("AsyncMaintenanceCycle",f"maintenance_{owner_id}",self.POLICY_VERSION,{"owner_id":owner_id,"claim_count":len(scoped),"temporal_claims_deferred":deferred},{"conflict_ids":[x.group_id for x in conflicts],"reconciliation_statuses":[x.status.value for x in reconciliations],"pruning_count":len(analyses)})
        return MaintenanceReport(owner_id,conflicts,tuple(reconciliations),tuple(analyses),trace.trace_id)

