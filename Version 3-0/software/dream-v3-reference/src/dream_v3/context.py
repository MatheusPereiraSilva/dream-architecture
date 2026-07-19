from __future__ import annotations

from dataclasses import dataclass

from .errors import ContractViolation
from .models import EpisodicUnitV3, GateAction, GateDecision
from .trace import TraceStore


@dataclass(frozen=True, slots=True)
class AuthorizedCandidate:
    memory: EpisodicUnitV3
    gate: GateDecision
    relevance: float


@dataclass(frozen=True, slots=True)
class ContextEntry:
    memory_id: str
    authority_label: str
    content: str
    relevance: float
    influence_score: float
    trace_id: str


@dataclass(frozen=True, slots=True)
class InjectionManifest:
    owner_id: str
    query: str
    entries: tuple[ContextEntry, ...]
    omitted_memory_ids: tuple[str, ...]
    trace_id: str


@dataclass(frozen=True, slots=True)
class GovernedContext:
    text: str
    manifest: InjectionManifest


class GovernedContextBuilder:
    ALLOWED = {GateAction.ALLOW, GateAction.ALLOW_AS_UNCERTAIN, GateAction.ARBITRATE}

    def __init__(self, trace_store: TraceStore, max_characters: int = 6000) -> None:
        if max_characters < 100: raise ValueError("max_characters must be at least 100")
        self.trace_store = trace_store; self.max_characters = max_characters

    def build(self, *, owner_id: str, query: str, candidates: tuple[AuthorizedCandidate, ...]) -> GovernedContext:
        entries: list[ContextEntry] = []; omitted: list[str] = []; remaining = self.max_characters
        for item in candidates:
            memory, gate = item.memory, item.gate
            if memory.scope.owner_id != owner_id:
                raise ContractViolation("cross-owner candidate reached context builder")
            if gate.memory_id != memory.memory_id:
                raise ContractViolation("gate decision does not match memory")
            if gate.action not in self.ALLOWED:
                omitted.append(memory.memory_id); continue
            label = {GateAction.ALLOW:"AUTHORIZED", GateAction.ALLOW_AS_UNCERTAIN:"UNCERTAIN", GateAction.ARBITRATE:"CONFLICT"}[gate.action]
            rendered = f"[{label} | memory_id={memory.memory_id} | trace={gate.trace_id}]\n{memory.content}"
            if len(rendered) > remaining:
                omitted.append(memory.memory_id); continue
            remaining -= len(rendered)
            entries.append(ContextEntry(memory.memory_id,label,memory.content,item.relevance,gate.influence_score,gate.trace_id))
        text = "\n\n".join(f"[{e.authority_label} | memory_id={e.memory_id}]\n{e.content}" for e in entries)
        trace = self.trace_store.append("GovernedContextBuilder", "context_batch", "context-v0.2", {"owner_id":owner_id,"query":query,"candidate_ids":[c.memory.memory_id for c in candidates]}, {"injected_ids":[e.memory_id for e in entries],"omitted_ids":omitted,"characters":len(text)})
        manifest = InjectionManifest(owner_id,query,tuple(entries),tuple(omitted),trace.trace_id)
        return GovernedContext(text,manifest)

