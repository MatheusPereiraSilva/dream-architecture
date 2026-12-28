from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum

from .models import EpisodicUnitV3, InfluenceState
from .store import InMemoryVersionedMemoryStore


class PruningRecommendation(StrEnum):
    RETAIN="RETAIN"
    DORMANT="DORMANT"
    ARCHIVE="ARCHIVE"
    PRUNE_CANDIDATE="PRUNE_CANDIDATE"


@dataclass(frozen=True, slots=True)
class PruningAnalysis:
    memory_id: str
    recommendation: PruningRecommendation
    utility_score: float
    reason_codes: tuple[str, ...]


class PruningCandidateAnalyzer:
    """Produces recommendations only; it has no delete capability."""
    POLICY_VERSION="pruning-reference-v0.3"

    def __init__(self, store: InMemoryVersionedMemoryStore) -> None: self.store=store

    def _lineage_dependencies(self, owner_id: str) -> set[str]:
        deps=set()
        for item in self.store.list_latest(owner_id): deps.update(item.memory.provenance.derived_from)
        return deps

    def analyze(self, memory: EpisodicUnitV3, *, marginal_utility: float, redundancy: float, now: datetime | None=None) -> PruningAnalysis:
        memory.validate(); marginal_utility=max(0,min(1,marginal_utility)); redundancy=max(0,min(1,redundancy)); reasons=[]
        if memory.governance.user_locked: return PruningAnalysis(memory.memory_id,PruningRecommendation.RETAIN,1.0,("USER_LOCKED",))
        if memory.memory_id in self._lineage_dependencies(memory.scope.owner_id): return PruningAnalysis(memory.memory_id,PruningRecommendation.RETAIN,1.0,("LINEAGE_DEPENDENCY",))
        if memory.influence.state in {InfluenceState.QUARANTINED,InfluenceState.CONFLICTED}: return PruningAnalysis(memory.memory_id,PruningRecommendation.ARCHIVE,.5,("CONFLICT_REQUIRES_PRESERVATION",))
        try:
            created=datetime.fromisoformat(memory.created_at.replace("Z","+00:00")); age_days=max(((now or datetime.now(timezone.utc))-created).total_seconds()/86400,0)
        except ValueError: age_days=0; reasons.append("INVALID_AGE")
        age_pressure=min(age_days/365,1); utility=.45*marginal_utility+.25*(1-redundancy)+.20*memory.epistemic.confidence+.10*(1-age_pressure); utility=round(utility,6)
        if utility<.18 and redundancy>.75 and age_days>30: rec=PruningRecommendation.PRUNE_CANDIDATE; reasons.append("LOW_UTILITY_REDUNDANT_OLD")
        elif utility<.35: rec=PruningRecommendation.ARCHIVE; reasons.append("LOW_UTILITY")
        elif utility<.55: rec=PruningRecommendation.DORMANT; reasons.append("MODERATE_UTILITY")
        else: rec=PruningRecommendation.RETAIN; reasons.append("USEFUL")
        return PruningAnalysis(memory.memory_id,rec,utility,tuple(reasons))

