from dataclasses import dataclass, field

from .errors import PolicyError


@dataclass(frozen=True, slots=True)
class InfluenceWeights:
    confidence: float = 0.25
    source_reliability: float = 0.20
    provenance_integrity: float = 0.20
    temporal_relevance: float = 0.15
    salience: float = 0.10
    uncertainty_penalty: float = 0.15
    contradiction_penalty: float = 0.35


@dataclass(frozen=True, slots=True)
class InfluencePolicyConfig:
    version: str = "influence-reference-v0.1"
    weights: InfluenceWeights = field(default_factory=InfluenceWeights)
    allow_threshold: float = 0.55
    uncertain_threshold: float = 0.30
    quarantine_contradiction_threshold: float = 0.75
    max_uncertainty_for_allow: float = 0.55
    min_provenance_for_allow: float = 0.50

    def validate(self) -> None:
        if not self.version:
            raise PolicyError("policy version is required")
        for name in ("allow_threshold", "uncertain_threshold", "quarantine_contradiction_threshold", "max_uncertainty_for_allow", "min_provenance_for_allow"):
            value = getattr(self, name)
            if not 0 <= value <= 1:
                raise PolicyError(f"{name} must be between 0 and 1")
        if self.uncertain_threshold > self.allow_threshold:
            raise PolicyError("uncertain_threshold cannot exceed allow_threshold")
        for name, value in self.weights.__dict__.items() if hasattr(self.weights, "__dict__") else ((f.name, getattr(self.weights, f.name)) for f in __import__('dataclasses').fields(self.weights)):
            if value < 0:
                raise PolicyError(f"weight {name} cannot be negative")

