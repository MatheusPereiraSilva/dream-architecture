from dataclasses import dataclass

from .errors import ContractViolation
from .models import FeedbackEventType


@dataclass(frozen=True, slots=True)
class FeedbackEffect:
    may_update_ttl: bool
    may_update_confidence: bool


class FeedbackValidationPolicy:
    """Exposure events are audit-only; evidence-bearing events require external validation."""

    AUDIT_ONLY = {FeedbackEventType.RETRIEVED, FeedbackEventType.INJECTED, FeedbackEventType.USED}

    def evaluate(self, event_type: FeedbackEventType, *, validated_evidence: bool = False) -> FeedbackEffect:
        if event_type in self.AUDIT_ONLY:
            return FeedbackEffect(False, False)
        if not validated_evidence:
            raise ContractViolation("CONFIRMED/CORRECTED requires validated evidence")
        return FeedbackEffect(True, True)

