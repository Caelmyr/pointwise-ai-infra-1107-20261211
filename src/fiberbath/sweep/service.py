"""Report ordinary marginal summaries and evidence completeness."""
from fiberbath.rack.contracts import DIRECTIONS
from fiberbath.rack.service import array,branch,fields,integer,token

from .loopgap import loop_report
from .windows import by_mark,frequencies,joint_grid,read

__all__ = ['loop_report']


def overview(rack,evidence):
    return {'id':evidence.name,'gauge':evidence.gauge,'reference':evidence.reference,
            'marks':by_mark(rack.grid,evidence.readings)}


def cycle_inventory(rack,evidence):
    cycles = joint_grid(rack,evidence)
    return {'sweep':evidence.name,'registered_cycles':len(cycles),
            'complete_cycles':sum(x['complete'] for x in cycles),'cycles':cycles}


def branch_export(rack,evidence,payload):
    fields(payload,('direction',),('cycle',))
    direction = branch(payload['direction'])
    cycle = payload.get('cycle')
    if cycle is not None:
        cycle = token(cycle,'cycle')
    rows = [row for row in evidence.readings if row.direction == direction and (cycle is None or row.cycle == cycle)]
    return {'sweep':evidence.name,'direction':direction,'cycle':cycle,
            'readings':[row.wire() for row in rows], 'summary':frequencies(rows)}


def cycle_sheet(rack,evidence):
    readings = {}
    for row in evidence.readings:
        readings.setdefault(row.cycle,{}).setdefault(row.direction,[]).append(row)
    cycles = []
    for cycle,branches in sorted(readings.items()):
        summaries = {key:frequencies(branches.get(key,[])) for key in DIRECTIONS}
        cycles.append({'cycle':cycle,'branches':summaries})
    return {'sweep':evidence.name,'grid':list(rack.grid),'cycles':cycles}


def compare(rack,left,right):
    first,second = [overview(rack,e)['marks'] for e in (left,right)]
    return {'sweeps':[left.name,right.name],'same_marginals':first==second,
            'mark_counts':[[row['point'],row['count']] for row in first],
            'different_marks':[a['point'] for a,b in zip(first,second) if a!=b]}


def instrument_register(rack, evidence):
    """Show separate measured and modeled index envelopes at surveyed marks."""
    marks = {x:{'optical':[],'predicted':[]} for x in rack.grid}
    for row in evidence.readings:
        measured = marks[row.point]
        measured['optical'].append(row.optical)
        measured['predicted'].append(row.estimate)
    lines = []
    for mark, measures in marks.items():
        counts = {'point':mark,'samples':len(measures['optical'])}
        for key, sample in measures.items():
            counts[key] = {'min':min(sample, default=None), 'max':max(sample, default=None), 'sum':sum(sample)}
        lines.append(counts)
    return {'sweep':evidence.name,'gauge':evidence.gauge,'marks':lines}


def missing_intervals(rack, evidence):
    """List survey ambiguity as spans on the original humidity grid."""
    index = {point:position for position,point in enumerate(rack.grid)}
    findings = []
    for cycle in joint_grid(rack,evidence):
        for direction, missing in cycle['missing'].items():
            runs = []
            for point in missing:
                at = index[point]
                if runs and at == runs[-1][1] + 1:
                    runs[-1][1] = at
                else:
                    runs.append([at,at])
            findings.append({
                'cycle': cycle['cycle'],'direction': direction,
                'holes':[{'ends':[rack.grid[a],rack.grid[b]],'marks':b-a+1} for a,b in runs],
            })
    return {'grid':list(rack.grid),'sweep':evidence.name,'coverage':findings}


def preset_index(rack,evidence,request):
    """Retrieve the survey at selected actual instrument marks."""
    fields(request,('marks',))
    selected=[integer(v,'wanted mark',rack.low,rack.high) for v in array(request['marks'],'marks',1,len(rack.grid))]
    chosen=set(selected)
    if len(chosen)!=len(selected) or not chosen.issubset(rack.grid):
        raise ValueError('survey marks must be distinct and registered')
    stored={point:[] for point in selected}
    for entry in evidence.readings:
        if entry.point in stored:
            stored[entry.point].append(entry.wire())
    return {'sweep':evidence.name,'marks':[{'point':x,'observations':stored[x]} for x in selected]}
