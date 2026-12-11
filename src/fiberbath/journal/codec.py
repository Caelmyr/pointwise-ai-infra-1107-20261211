"""Encode and verify independent immutable journal records."""
import hashlib
import json

from .contracts import Corrupt,Row

SCHEMA = '''
CREATE TABLE IF NOT EXISTS lab_log(
    lot TEXT NOT NULL,
    kind TEXT NOT NULL,
    id TEXT NOT NULL,
    generation INTEGER NOT NULL,
    claims TEXT,
    digest TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY(lot, kind, id),
    UNIQUE(lot, generation),
    UNIQUE(lot, kind, claims)
);
CREATE INDEX IF NOT EXISTS log_lot_kind_idx ON lab_log(lot,kind,id);
'''


def encode(lot,kind,key,body):
    payload = json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    material = json.dumps([lot,kind,key,payload],separators=(',',':'),ensure_ascii=False).encode()
    return payload,hashlib.sha256(material).hexdigest()


def decode(record):
    lot,kind,key,generation,digest,payload = record
    try:
        body = json.loads(payload)
        if not isinstance(body,dict) or body.get('id') != key:
            raise Corrupt('journal body identity has changed')
        if encode(lot,kind,key,body)[1] != digest:
            raise Corrupt('journal material digest has changed')
    except (TypeError,ValueError) as error:
        raise Corrupt('journal contents are unreadable') from error
    return Row(lot,kind,key,generation,digest,body)
