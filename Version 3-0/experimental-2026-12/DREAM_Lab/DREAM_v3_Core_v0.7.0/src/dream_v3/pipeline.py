from __future__ import annotations

from dataclasses import dataclass

from .context import AuthorizedCandidate, GovernedContext, GovernedContextBuilder
from .gate import HygieneGate
from .influence import InfluencePolicyEngine
from .models import normalize_instant, utc_now
from .retrieval import LexicalRetrievalEngine, RetrievalCandidate


@dataclass(frozen=True, slots=True)
class PipelineResult:
    retrieved: tuple[RetrievalCandidate, ...]
    context: GovernedContext
    authorized: tuple[AuthorizedCandidate, ...] = ()


class GovernedMemoryPipeline:
    def __init__(self, retrieval: LexicalRetrievalEngine, influence: InfluencePolicyEngine, gate: HygieneGate, context_builder: GovernedContextBuilder) -> None:
        self.retrieval=retrieval; self.influence=influence; self.gate=gate; self.context_builder=context_builder

    def run(self, *, owner_id: str, query: str, limit: int = 10, as_of: str | None = None) -> PipelineResult:
        as_of = normalize_instant(as_of if as_of is not None else utc_now())
        with self.retrieval.store.read_transaction():
            ranked = self.retrieval.retrieve(owner_id=owner_id, query=query, limit=None) if limit > 0 else ()
            retrieved: list[RetrievalCandidate] = []
            governed: list[AuthorizedCandidate] = []
            admitted = 0
            for candidate in ranked:
                retrieved.append(candidate)
                influence = self.influence.evaluate(candidate.memory, salience=candidate.relevance, temporal_relevance=0.5)
                gate = self.gate.decide(candidate.memory, influence, query=query, as_of=as_of)
                governed.append(AuthorizedCandidate(candidate.memory, gate, candidate.relevance))
                if gate.action in self.context_builder.ALLOWED:
                    admitted += 1
                    if admitted >= limit:
                        break
            context = self.context_builder.build(owner_id=owner_id, query=query, candidates=tuple(governed), as_of=as_of)
            return PipelineResult(tuple(retrieved), context, tuple(governed))
