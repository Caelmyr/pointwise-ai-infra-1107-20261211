"""Legacy independent lab certificate and signed installation parameters."""
from fractions import Fraction
import hashlib
import json

from fiberbath.rack.contracts import MAX_SIGNAL
from fiberbath.rack.service import array,branch,fields,integer,token

from .contracts import Cartridge,Certificate


def attachment(request,evidence):
    fields(request,('id','sweep','reader','difference','serial'))
    if request['sweep'] != evidence.name:
        raise ValueError('external certificate identifies a different sweep')
    a,b = array(request['difference'],'difference',2,2)
    score = Fraction(integer(a,'numerator',-MAX_SIGNAL,MAX_SIGNAL),integer(b,'denominator',1,MAX_SIGNAL))
    return Certificate(token(request['id'],'certificate'),evidence.name,token(request['reader'],'reader'),
                       score,token(request['serial'],'external serial'))


def seal_body(body):
    canonical = json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def register(rack,certificate,raw):
    fields(raw,('id','certificate','cartridge','direction','operator'))
    if raw['certificate'] != certificate['id']:
        raise ValueError('cartridge references a different certificate')
    return build_cartridge(rack,raw,certificate['id'],certificate['sweep'],
                           reader=certificate['reader'])


def open_register(rack,raw,sweep_id):
    """Build the frozen cartridge for a shift opened directly from a sweep.

    The numeric loop permission is checked by the desk action before this
    builder runs; the opening record binds the sweep fingerprint and report.
    """
    fields(raw,('id','sweep','cartridge','direction','operator'))
    if raw['sweep'] != sweep_id:
        raise ValueError('opening references a different sweep')
    return build_cartridge(rack,raw,sweep_id,sweep_id)


def build_cartridge(rack,raw,evidence,sweep,reader=None):
    operator = token(raw['operator'],'operator')
    if reader is not None and operator == reader:
        raise ValueError('reader and installation operator must be independent')
    direction = branch(raw['direction'])
    origin = rack.low if direction == 'rising' else rack.high
    return Cartridge(token(raw['id'],'shift'),rack.lot,evidence,sweep,
                     token(raw['cartridge'],'cartridge serial'),operator,direction,origin,
                     rack.low,rack.high,rack.runup)
