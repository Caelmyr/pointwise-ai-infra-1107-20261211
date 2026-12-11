"""Read ordinary rack parameters and publication plans."""
from .forms import array,branch,fields,integer,read,token


def use_register(rack):
    return {'lot':rack.lot,'uses':[use.wire() for use in rack.uses],
            'by_office':sorted({use.office for use in rack.uses})}


def grid_map(rack):
    intervals = [{'from':a,'to':b,'width':b-a} for a,b in zip(rack.grid,rack.grid[1:])]
    return {'lot':rack.lot,'grid':list(rack.grid),'intervals':intervals,
            'total_width':rack.grid[-1]-rack.grid[0],'span':[rack.low,rack.high]}


def engineering_ranges(rack, request):
    fields(request, ('from','to'), ('office',))
    low = integer(request['from'],'from',rack.low,rack.high)
    high = integer(request['to'],'to',low,rack.high)
    office = request.get('office')
    if office is not None:
        office = token(office,'office')
    chosen = [job.wire() for job in rack.uses if low <= job.goal <= high and (office is None or office == job.office)]
    return {'lot':rack.lot,'inclusive':[low,high],'office':office,'orders':chosen}


def lot_card(rack):
    by_medium = {}
    for job in rack.uses:
        group = by_medium.setdefault(job.medium, {'uses':[], 'minimum':job.goal, 'maximum':job.goal})
        group['minimum'] = min(group['minimum'],job.goal)
        group['maximum'] = max(group['maximum'],job.goal)
        group['uses'].append(job.key)
    return {'lot':rack.lot,'reference':rack.reference,'gauge':rack.gauge,'by_medium':by_medium,
            'inspection_range':grid_map(rack),'settling_distance':rack.runup}


def select_jobs(rack, request):
    fields(request, ('uses',))
    keys = [token(x,'use') for x in array(request['uses'],'uses',1,len(rack.uses))]
    if len(set(keys)) != len(keys):
        raise ValueError('a job can appear once in a manifest')
    chosen = [rack.lookup(key) for key in keys]
    return {'lot':rack.lot,'uses':[job.wire() for job in chosen]}


def requester_sheet(rack, request):
    fields(request, ('office',), ('medium',))
    office = token(request['office'],'requesting office')
    medium = request.get('medium')
    if medium is not None:
        medium = token(medium,'medium')
    chosen = [job for job in rack.uses if job.office == office and (medium is None or job.medium == medium)]
    by_humidity = {}
    for job in chosen:
        by_humidity.setdefault(job.goal,[]).append(job.key)
    return {
        'lot': rack.lot,
        'office': office,
        'medium': medium,
        'total': len(chosen),
        'target_register': [
            {'humidity':humidity,'job_ids':by_humidity[humidity]} for humidity in sorted(by_humidity)
        ],
    }


def anchor_check(rack, request):
    fields(request, ('points',))
    given = array(request['points'],'inspector marks',1,256)
    marks = [integer(value,'mark',rack.low,rack.high) for value in given]
    present = set(marks)
    registered = set(rack.grid)
    return {
        'lot': rack.lot,
        'matched': sorted(present & registered),
        'missing': sorted(registered - present),
        'off_grid': sorted(present - registered),
        'duplicate_marks': len(marks)-len(present),
    }


def coupon_totals(rack):
    grouped={}
    for job in rack.uses:
        group=grouped.setdefault(job.office,{'jobs':0,'mediums':set(),'marks':set()})
        group['jobs']+=1
        group['mediums'].add(job.medium)
        group['marks'].add(job.goal)
    return {'lot':rack.lot,'offices':[
        {'office':key,'jobs':group['jobs'],'media':sorted(group['mediums']),'marks':sorted(group['marks'])}
        for key,group in sorted(grouped.items())
    ]}
