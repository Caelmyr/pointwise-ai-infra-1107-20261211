"""Index observations by actual grid mark and measurement direction."""
from collections import Counter

from fiberbath.rack.contracts import DIRECTIONS,MAX_SIGNAL
from fiberbath.rack.service import array,branch,fields,integer,token

from .contracts import MAX_CYCLES,MAX_SWEEP_READS,Reading,Set


def read(raw,rack):
    fields(raw,('id','reference','gauge','readings'))
    if (raw['reference'], raw['gauge']) != (rack.reference, rack.gauge):
        raise ValueError('sweep is for a different reference or gauge')
    indexed = {}
    allowed = set(rack.grid)
    for entry in array(raw['readings'],'readings',0,MAX_SWEEP_READS):
        fields(entry, ('cycle','direction','point','optical','estimate'))
        cycle = token(entry['cycle'],'cycle')
        direction = branch(entry['direction'])
        x = integer(entry['point'],'mark',rack.low,rack.high)
        if x not in allowed:
            raise ValueError('reading is outside declared inspection grid')
        key = (cycle,direction,x)
        if key in indexed:
            raise ValueError('repeat observation in the same cycle, branch and mark')
        measured = integer(entry['optical'],'optical',-MAX_SIGNAL,MAX_SIGNAL)
        forecast = integer(entry['estimate'],'estimate',-MAX_SIGNAL,MAX_SIGNAL)
        indexed[key] = Reading(cycle,direction,x,measured,forecast)
    if len({key[0] for key in indexed}) > MAX_CYCLES:
        raise ValueError('too many cycles in one recorded sweep')
    return Set(token(raw['id'],'sweep'),rack.gauge,rack.reference,tuple(indexed[k] for k in sorted(indexed)))


def frequencies(readings):
    counts = Counter(row.difference for row in readings)
    if not counts:
        return {'count':0,'total':0,'minimum':None,'maximum':None,'histogram':[]}
    return {'count':sum(counts.values()),'total':sum(key*amount for key,amount in counts.items()),
            'minimum':min(counts),'maximum':max(counts),'histogram':[[x,counts[x]] for x in sorted(counts)]}


def joint_grid(rack,evidence):
    indexed = {}
    for row in evidence.readings:
        indexed.setdefault((row.cycle,row.direction),set()).add(row.point)
    cycles = sorted({row.cycle for row in evidence.readings})
    grid = set(rack.grid)
    rows = []
    for cycle in cycles:
        missing = {direction:sorted(grid-indexed.get((cycle,direction),set())) for direction in DIRECTIONS}
        rows.append({'cycle':cycle,'complete':not any(missing.values()),'missing':missing})
    return rows


def by_mark(grid,readings):
    groups = {point:[] for point in grid}
    for row in readings:
        groups[row.point].append(row)
    return [{'point':x,**frequencies(rows)} for x,rows in groups.items()]
