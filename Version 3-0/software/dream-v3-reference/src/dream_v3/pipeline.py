from __future__ import annotations

from dataclasses import dataclass

from .context import AuthorizedCandidate, GovernedContext, GovernedContextBuilder
from .gate import HygieneGate
from .influence import InfluencePolicyEngine
from .retrieval import LexicalRetrievalEngine, RetrievalCandidate


@dataclass(frozen=True, slots=True)
class PipelineResult:
    retrieved: tuple[RetrievalCandidate, ...]
    context: GovernedContext


class GovernedMemoryPipeline:
    def __init__(self, retrieval: LexicalRetrievalEngine, influence: InfluencePolicyEngine, gate: HygieneGate, context_builder: GovernedContextBuilder) -> None:
        self.retrieval=retrieval; self.influence=influence; self.gate=gate; self.context_builder=context_builder

    def run(self, *, owner_id: str, query: str, limit: int = 10) -> PipelineResult:
        retrieved=self.retrieval.retrieve(owner_id=owner_id,query=query,limit=limit)
        governed: list[AuthorizedCandidate]=[]
        for candidate in retrieved:
            # Relevance contributes only as request-specific salience; retention data remains excluded.
            influence=self.influence.evaluate(candidate.memory,salience=candidate.relevance,temporal_relevance=0.5)
            gate=self.gate.decide(candidate.memory,influence)
            governed.append(AuthorizedCandidate(candidate.memory,gate,candidate.relevance))
        context=self.context_builder.build(owner_id=owner_id,query=query,candidates=tuple(governed))
        return PipelineResult(retrieved,context)

