from __future__ import annotations

from dataclasses import dataclass
import math
import re

from .models import EpisodicUnitV3, InfluenceState
from .store import InMemoryVersionedMemoryStore


TOKEN = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9_]+", re.UNICODE)


def terms(text: str) -> set[str]:
    return {t.casefold() for t in TOKEN.findall(text) if len(t) > 1}


@dataclass(frozen=True, slots=True)
class RetrievalCandidate:
    memory: EpisodicUnitV3
    relevance: float
    matched_terms: tuple[str, ...]
    rank: int


class LexicalRetrievalEngine:
    """Deterministic baseline retriever. Relevance is not epistemic authority."""

    def __init__(self, store: InMemoryVersionedMemoryStore) -> None:
        self.store = store

    def retrieve(self, *, owner_id: str, query: str, limit: int | None = 10) -> tuple[RetrievalCandidate, ...]:
        if limit is not None and limit < 1: return ()
        query_terms = terms(query)
        if not query_terms: return ()
        scored: list[tuple[float, tuple[str, ...], EpisodicUnitV3]] = []
        for item in self.store.list_latest(owner_id):
            memory = item.memory
            if memory.governance.deletion_requested_at or memory.influence.state in {InfluenceState.PRUNED, InfluenceState.ARCHIVED}:
                continue
            memory_terms = terms(memory.content)
            matched = tuple(sorted(query_terms & memory_terms))
            if not matched: continue
            # Ochiai coefficient: bounded lexical overlap, deterministic and explainable.
            relevance = len(matched) / math.sqrt(len(query_terms) * max(len(memory_terms), 1))
            scored.append((round(relevance, 6), matched, memory))
        scored.sort(key=lambda x: (-x[0], x[2].memory_id))
        return tuple(RetrievalCandidate(m, rel, matched, rank) for rank, (rel, matched, m) in enumerate(scored[:limit], 1))
