"""Persisted record kinds, conflicts and reference lookups."""
from dataclasses import dataclass

RECORDS = frozenset({'rack','sweep','certificate','shift','trace','supplement','parcel','ack'})


class Conflict(ValueError):
    pass


class Unknown(KeyError):
    pass


class Corrupt(RuntimeError):
    pass


@dataclass(frozen=True)
class Row:
    lot: str
    kind: str
    id: str
    generation: int
    digest: str
    content: dict
