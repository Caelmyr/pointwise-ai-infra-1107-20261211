"""Transport limits and immutable responses."""
from dataclasses import dataclass

MAX_BODY = 2_000_000
JSON_TYPE = 'application/json; charset=utf-8'


@dataclass(frozen=True)
class Reply:
    status: int
    body: object
    mime: str = JSON_TYPE
