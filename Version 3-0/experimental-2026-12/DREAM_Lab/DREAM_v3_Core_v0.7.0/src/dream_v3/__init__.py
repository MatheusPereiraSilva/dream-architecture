"""DREAM v3 governed episodic-memory reference core."""

from .gate import HygieneGate
from .influence import InfluencePolicyEngine
from .migration import migrate_v2
from .models import EpisodicUnitV3, TemporalValidity
from .policy import InfluencePolicyConfig
from .trace import InMemoryTraceStore
from .context import GovernedContextBuilder
from .pipeline import GovernedMemoryPipeline
from .retrieval import LexicalRetrievalEngine
from .store import InMemoryVersionedMemoryStore
from .contradiction import ClaimProjection, ContradictionDetector
from .consolidation import SemanticConsolidationEngine
from .maintenance import AsyncMaintenanceCycle
from .pruning import PruningCandidateAnalyzer
from .reconciliation import EpistemicReconciliationEngine

__all__ = [
    "EpisodicUnitV3", "TemporalValidity", "HygieneGate", "InfluencePolicyConfig",
    "InfluencePolicyEngine", "InMemoryTraceStore", "migrate_v2",
    "GovernedContextBuilder", "GovernedMemoryPipeline",
    "LexicalRetrievalEngine", "InMemoryVersionedMemoryStore",
    "ClaimProjection", "ContradictionDetector", "SemanticConsolidationEngine",
    "AsyncMaintenanceCycle", "PruningCandidateAnalyzer",
    "EpistemicReconciliationEngine",
]

