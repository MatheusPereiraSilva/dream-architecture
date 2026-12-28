from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from threading import RLock

from .errors import ContractViolation
from .models import EpisodicUnitV3


@dataclass(frozen=True, slots=True)
class StoredVersion:
    version: int
    memory: EpisodicUnitV3


class InMemoryVersionedMemoryStore:
    """Owner-scoped reference store; persistence adapters must preserve this contract."""

    def __init__(self) -> None:
        self._data: dict[tuple[str, str], list[EpisodicUnitV3]] = {}
        self._lock = RLock()
        self._deleted: set[tuple[str, str]] = set()

    @contextmanager
    def read_transaction(self):
        """Keep the snapshot current through context construction in this reference store."""
        with self._lock:
            yield

    @staticmethod
    def _dependencies(memory: EpisodicUnitV3) -> set[str]:
        return set(memory.provenance.derived_from).union(
            mid for step in memory.provenance.compression_lineage
            for mid in step.input_ids
        )

    def _cascade_delete(self, owner_id: str, memory_id: str) -> None:
        doomed = {memory_id}
        # Include historical versions, not just the latest representation.
        changed = True
        while changed:
            before = len(doomed)
            for (owner, mid), versions in self._data.items():
                if owner == owner_id and any(self._dependencies(v) & doomed for v in versions):
                    doomed.add(mid)
            changed = len(doomed) != before
        for mid in doomed:
            key = (owner_id, mid)
            self._data.pop(key, None)
            self._deleted.add(key)

    def put(self, memory: EpisodicUnitV3) -> StoredVersion | None:
        memory.validate()
        key = (memory.scope.owner_id, memory.memory_id)
        with self._lock:
            if memory.governance.deletion_requested_at:
                self._cascade_delete(*key)
                # No content is persisted, and the return value signals deletion.
                return None
            if key in self._deleted or any(
                (memory.scope.owner_id, mid) in self._deleted
                for mid in self._dependencies(memory)
            ):
                raise ContractViolation("deleted memory or lineage cannot be restored")
            versions = self._data.setdefault(key, [])
            versions.append(deepcopy(memory))
            return StoredVersion(len(versions), deepcopy(versions[-1]))

    def get(self, owner_id: str, memory_id: str, version: int | None = None) -> StoredVersion | None:
        with self._lock:
            versions = self._data.get((owner_id, memory_id))
            if not versions: return None
            index = len(versions) - 1 if version is None else version - 1
            if index < 0 or index >= len(versions): return None
            return StoredVersion(index + 1, deepcopy(versions[index]))

    def list_latest(self, owner_id: str) -> tuple[StoredVersion, ...]:
        with self._lock:
            result = [StoredVersion(len(v), deepcopy(v[-1])) for (owner, _), v in self._data.items() if owner == owner_id]
        return tuple(sorted(result, key=lambda item: item.memory.memory_id))

    def delete(self, owner_id: str, memory_id: str) -> None:
        with self._lock:
            if (owner_id, memory_id) not in self._data:
                raise ContractViolation("memory not found in owner scope")
            self._cascade_delete(owner_id, memory_id)

