from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any, Protocol

from .models import utc_now


@dataclass(frozen=True, slots=True)
class DecisionTrace:
    trace_id: str
    timestamp: str
    component: str
    memory_id: str
    policy_version: str
    inputs_json: str
    decision_json: str
    previous_hash: str | None
    record_hash: str

    @property
    def inputs(self) -> dict[str, Any]:
        return json.loads(self.inputs_json)

    @property
    def decision(self) -> dict[str, Any]:
        return json.loads(self.decision_json)


class TraceStore(Protocol):
    def append(self, component: str, memory_id: str, policy_version: str, inputs: dict[str, Any], decision: dict[str, Any]) -> DecisionTrace: ...
    def get(self, trace_id: str) -> DecisionTrace | None: ...


class InMemoryTraceStore:
    """Append-only hash chain for reference testing; replace with durable storage in production."""

    def __init__(self) -> None:
        self._records: list[DecisionTrace] = []
        self._index: dict[str, int] = {}

    def get(self, trace_id: str) -> DecisionTrace | None:
        index = self._index.get(trace_id)
        if index is None:
            return None
        record = self._records[index]
        body = {key: getattr(record, key) for key in (
            "timestamp", "component", "memory_id", "policy_version",
            "inputs_json", "decision_json", "previous_hash")}
        digest = sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if record.trace_id != trace_id or record.record_hash != digest or trace_id != f"trace_{digest[:24]}":
            return None
        return record

    @property
    def records(self) -> tuple[DecisionTrace, ...]:
        return tuple(self._records)

    def append(self, component: str, memory_id: str, policy_version: str, inputs: dict[str, Any], decision: dict[str, Any]) -> DecisionTrace:
        previous = self._records[-1].record_hash if self._records else None
        body = {"timestamp": utc_now(), "component": component, "memory_id": memory_id, "policy_version": policy_version, "inputs_json": json.dumps(inputs, sort_keys=True, separators=(",", ":")), "decision_json": json.dumps(decision, sort_keys=True, separators=(",", ":")), "previous_hash": previous}
        digest = sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        record = DecisionTrace(trace_id=f"trace_{digest[:24]}", record_hash=digest, **body)
        self._index[record.trace_id] = len(self._records)
        self._records.append(record)
        return record

    def verify_chain(self) -> bool:
        previous = None
        for record in self._records:
            body = {"timestamp":record.timestamp,"component":record.component,"memory_id":record.memory_id,"policy_version":record.policy_version,"inputs_json":record.inputs_json,"decision_json":record.decision_json,"previous_hash":record.previous_hash}
            expected = record.record_hash
            if body["previous_hash"] != previous: return False
            actual = sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if actual != expected: return False
            previous = expected
        return True
