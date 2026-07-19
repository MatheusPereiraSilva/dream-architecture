from __future__ import annotations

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

    def put(self, memory: EpisodicUnitV3) -> StoredVersion:
        memory.validate()
        key = (memory.scope.owner_id, memory.memory_id)
        with self._lock:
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
            del self._data[(owner_id, memory_id)]

