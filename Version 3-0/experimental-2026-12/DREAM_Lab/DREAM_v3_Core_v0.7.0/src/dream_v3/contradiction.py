from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import unicodedata


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold().strip()
    return " ".join(text.split())


@dataclass(frozen=True, slots=True)
class ClaimProjection:
    """Structured projection produced outside the contradiction core."""
    memory_id: str
    owner_id: str
    subject: str
    predicate: str
    value: str
    observed_at: str

    @property
    def key(self) -> tuple[str, str, str]:
        return self.owner_id, normalize(self.subject), normalize(self.predicate)

    @property
    def normalized_value(self) -> str:
        return normalize(self.value)


@dataclass(frozen=True, slots=True)
class ConflictGroup:
    group_id: str
    owner_id: str
    subject: str
    predicate: str
    claims: tuple[ClaimProjection, ...]


class ContradictionDetector:
    """Groups incompatible values for an identical structured claim key."""

    def detect(self, claims: tuple[ClaimProjection, ...]) -> tuple[ConflictGroup, ...]:
        grouped: dict[tuple[str, str, str], list[ClaimProjection]] = {}
        for claim in claims: grouped.setdefault(claim.key, []).append(claim)
        conflicts: list[ConflictGroup] = []
        for (owner, subject, predicate), items in sorted(grouped.items()):
            unique_values = {item.normalized_value for item in items}
            unique_memories = {item.memory_id for item in items}
            if len(unique_values) < 2 or len(unique_memories) < 2: continue
            ordered = tuple(sorted(items, key=lambda x: (x.observed_at, x.memory_id, x.normalized_value)))
            identity = "|".join((owner, subject, predicate, *(f"{x.memory_id}:{x.normalized_value}" for x in ordered)))
            gid = "conflict_" + sha256(identity.encode()).hexdigest()[:20]
            conflicts.append(ConflictGroup(gid, owner, subject, predicate, ordered))
        return tuple(conflicts)

