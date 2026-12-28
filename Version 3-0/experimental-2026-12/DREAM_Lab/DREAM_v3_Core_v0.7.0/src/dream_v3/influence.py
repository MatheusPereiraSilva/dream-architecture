from dataclasses import asdict

from .models import EpisodicUnitV3, InfluenceDecision, InfluenceFeatures
from .policy import InfluencePolicyConfig


class InfluencePolicyEngine:
    """Deterministic reference engine. It never reads retention/access counters."""

    def __init__(self, config: InfluencePolicyConfig | None = None) -> None:
        self.config = config or InfluencePolicyConfig(); self.config.validate()

    def evaluate(self, memory: EpisodicUnitV3, *, salience: float, temporal_relevance: float) -> InfluenceDecision:
        memory.validate(); w = self.config.weights
        provenance_integrity = {"INTACT": 1.0, "PARTIAL": 0.5, "LEGACY_UNVERIFIED": 0.2, "BROKEN": 0.0}.get(memory.provenance.integrity_status, 0.0)
        features = InfluenceFeatures(
            confidence=memory.epistemic.confidence,
            source_reliability=memory.epistemic.source_reliability,
            provenance_integrity=provenance_integrity,
            temporal_relevance=max(0.0, min(1.0, temporal_relevance)),
            salience=max(0.0, min(1.0, salience)),
            uncertainty=memory.epistemic.uncertainty,
            contradiction=memory.epistemic.contradiction_score,
        )
        positive = w.confidence*features.confidence + w.source_reliability*features.source_reliability + w.provenance_integrity*features.provenance_integrity + w.temporal_relevance*features.temporal_relevance + w.salience*features.salience
        penalty = w.uncertainty_penalty*features.uncertainty + w.contradiction_penalty*features.contradiction
        result = max(0.0, min(1.0, positive - penalty))
        reasons = [f"positive={positive:.4f}", f"penalty={penalty:.4f}", "retention_signals_excluded=true"]
        return InfluenceDecision(round(result, 6), features, self.config.version, tuple(reasons), memory.authorization_digest())

