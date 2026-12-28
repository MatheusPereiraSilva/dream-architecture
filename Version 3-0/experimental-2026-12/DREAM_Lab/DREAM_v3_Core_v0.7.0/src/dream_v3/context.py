from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from .errors import ContractViolation
from .models import EpisodicUnitV3, GateAction, GateDecision, normalize_instant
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
    as_of: str | None = None
    valid_from: str | None = None
    valid_until: str | None = None


@dataclass(frozen=True, slots=True)
class InjectionManifest:
    owner_id: str
    query: str
    entries: tuple[ContextEntry, ...]
    omitted_memory_ids: tuple[str, ...]
    trace_id: str
    as_of: str | None = None


@dataclass(frozen=True, slots=True)
class GovernedContext:
    text: str
    manifest: InjectionManifest


class GovernedContextBuilder:
    ALLOWED = {GateAction.ALLOW, GateAction.ALLOW_AS_UNCERTAIN, GateAction.ARBITRATE}

    def __init__(self, trace_store: TraceStore, max_characters: int = 6000) -> None:
        if max_characters < 100: raise ValueError("max_characters must be at least 100")
        self.trace_store = trace_store; self.max_characters = max_characters

    def build(self, *, owner_id: str, query: str, candidates: tuple[AuthorizedCandidate, ...], as_of: str | None = None) -> GovernedContext:
        as_of = normalize_instant(as_of)
        entries: list[ContextEntry] = []; omitted: list[str] = []; remaining = self.max_characters
        for item in candidates:
            memory, gate = item.memory, item.gate
            if memory.scope.owner_id != owner_id:
                raise ContractViolation("cross-owner candidate reached context builder")
            if gate.memory_id != memory.memory_id:
                raise ContractViolation("gate decision does not match memory")
            if gate.action not in self.ALLOWED:
                omitted.append(memory.memory_id); continue
            digest = memory.authorization_digest()
            query_digest = sha256(query.encode("utf-8")).hexdigest()
            trace_record = self.trace_store.get(gate.trace_id)
            if (gate.memory_digest != digest or gate.query_digest != query_digest or gate.as_of != as_of
                or trace_record is None or trace_record.component != "HygieneGate"
                or trace_record.memory_id != memory.memory_id
                or trace_record.inputs.get("owner_id") != owner_id
                or trace_record.inputs.get("memory_digest") != digest
                or trace_record.inputs.get("query_digest") != query_digest
                or trace_record.inputs.get("as_of") != as_of
                or trace_record.inputs.get("influence_score") != gate.influence_score
                or trace_record.decision.get("action") != gate.action.value
                or trace_record.decision.get("reason_codes") != list(gate.reason_codes)):
                raise ContractViolation("authorization does not match the current memory/query and gate trace")
            label = {GateAction.ALLOW:"AUTHORIZED", GateAction.ALLOW_AS_UNCERTAIN:"UNCERTAIN", GateAction.ARBITRATE:"CONFLICT"}[gate.action]
            validity = memory.temporal_validity
            if validity:
                if as_of is None or not validity.contains(as_of):
                    raise ContractViolation("temporal authorization outside claim validity")
                if "HISTORICAL_SUPERSESSION_SCOPE" in gate.reason_codes:
                    label = "HISTORICAL_" + label
                else:
                    label = label + "_AS_OF"
            time_scope = (f" | as_of={as_of} | valid_from={normalize_instant(validity.valid_from)} | valid_until={normalize_instant(validity.valid_until) or 'open'}"
                          if validity else "")
            rendered = f"[{label} | memory_id={memory.memory_id} | trace={gate.trace_id}{time_scope}]\n{memory.content}"
            if len(rendered) > remaining:
                omitted.append(memory.memory_id); continue
            remaining -= len(rendered)
            entries.append(ContextEntry(memory.memory_id,label,memory.content,item.relevance,gate.influence_score,gate.trace_id, as_of if validity else None, normalize_instant(validity.valid_from) if validity else None, normalize_instant(validity.valid_until) if validity else None))
        text = "\n\n".join(
            f"[{e.authority_label} | memory_id={e.memory_id}"
            + (f" | as_of={e.as_of} | valid_from={e.valid_from} | valid_until={e.valid_until or 'open'}" if e.as_of else "")
            + f"]\n{e.content}" for e in entries)
        trace = self.trace_store.append("GovernedContextBuilder", "context_batch", "context-v0.2", {"owner_id":owner_id,"query":query,"as_of":as_of,"candidate_ids":[c.memory.memory_id for c in candidates]}, {"injected_ids":[e.memory_id for e in entries],"omitted_ids":omitted,"characters":len(text)})
        manifest = InjectionManifest(owner_id,query,tuple(entries),tuple(omitted),trace.trace_id,as_of)
        return GovernedContext(text,manifest)

