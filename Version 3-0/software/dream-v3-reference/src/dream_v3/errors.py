class DreamV3Error(Exception):
    """Base error for the reference implementation."""


class ContractViolation(DreamV3Error):
    """Raised when a normative DREAM v3 invariant is violated."""


class PolicyError(DreamV3Error):
    """Raised for invalid or inconsistent policy configuration."""

