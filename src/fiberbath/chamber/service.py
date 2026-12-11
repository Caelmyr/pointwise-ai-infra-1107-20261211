"""Device inspection, dry-run estimates, and submitted excursions."""
from fiberbath.rack.service import array,fields,integer

from .trace import decode,intervals


def record(rack,item,raw):
    excursion = decode(rack,item,raw)
    return {**excursion.wire(),'shift':item['id'],'lot':rack.lot}


def verify_endpoint(rack,item,trace):
    job = rack.lookup(trace['job'])
    endpoint = trace['frames'][-1]
    if trace['cartridge_digest'] != item['digest'] or trace['shift'] != item['id']:
        raise ValueError('conditioning evidence does not belong to this cartridge')
    if endpoint['humidity'] != job.goal:
        raise ValueError('chamber did not reach job humidity')
    return {'job':job.key,'target':job.goal,'humidity':endpoint['humidity'],
            'optical':endpoint['optical'],'tick':endpoint['tick']}


def motion_report(rack,item,raw):
    excursion = decode(rack,item,raw)
    transitions = intervals(excursion.frames)
    return {'trace':excursion.name,'subject':excursion.subject,'observations':len(excursion.frames),
            'increment':sum(max(0,b.humidity-a.humidity) for a,b in transitions),
            'decrement':sum(max(0,a.humidity-b.humidity) for a,b in transitions),
            'held':sum(a.humidity==b.humidity for a,b in transitions),
            'elapsed':excursion.frames[-1].tick-excursion.frames[0].tick,
            'at_rest':excursion.frames[-1].humidity}


def photo_series(trace,raw):
    fields(raw,('start','end'))
    left = integer(raw['start'],'first tick',0,10**9)
    right = integer(raw['end'],'until tick',left,10**9)
    frames = [value for value in trace['frames'] if left <= value['tick'] < right]
    values = [frame['optical'] for frame in frames]
    return {'trace':trace['id'],'interval':[left,right],'frames':frames,'support':len(values),
            'optical_mean':[sum(values),len(values)] if values else None}


def trace_span(trace):
    frames = trace['frames']
    low = min(f['humidity'] for f in frames)
    high = max(f['humidity'] for f in frames)
    return {'trace':trace['id'],'shift':trace['shift'],'target_job':trace['job'],
            'marks':[low,high],'endpoint':frames[-1]['humidity'],
            'start_tick':frames[0]['tick'],'end_tick':frames[-1]['tick'],
            'sampling_gaps':[b['tick']-a['tick'] for a,b in zip(frames,frames[1:])]}


def extrema(trace):
    frames = trace['frames']
    minimum = min(f['optical'] for f in frames)
    maximum = max(f['optical'] for f in frames)
    return {
        'trace': trace['id'], 'minimum':minimum, 'maximum':maximum,
        'dark_ticks':[f['tick'] for f in frames if f['optical']==minimum],
        'bright_ticks':[f['tick'] for f in frames if f['optical']==maximum],
        'last_humidity':frames[-1]['humidity'], 'specimen':trace['subject'],
    }


def instrument_clock(trace,request):
    fields(request,('maximum_gap',))
    limit=integer(request['maximum_gap'],'maximum gap',1,10**9)
    gaps=[]
    for a,b in zip(trace['frames'],trace['frames'][1:]):
        step=b['tick']-a['tick']
        if step>limit:
            gaps.append({'ticks':[a['tick'],b['tick']],'duration':step})
    return {
        'trace':trace['id'], 'limit':limit, 'breaks':gaps, 'continuous':not gaps,
        'elapsed':trace['frames'][-1]['tick']-trace['frames'][0]['tick'],
    }


def mark_photos(trace,raw):
    fields(raw,('low','high'))
    low=integer(raw['low'],'first humidity',0,10**6)
    high=integer(raw['high'],'last humidity',low,10**6)
    by_tick=[]
    retained=[]
    for frame in trace['frames']:
        if low<=frame['humidity']<=high:
            retained.append(frame['optical'])
            by_tick.append([frame['tick'],frame['humidity']])
    return {
        'trace':trace['id'],'inclusive':[low,high],'observations':by_tick,
        'optical_extent':[min(retained),max(retained)] if retained else None,
        'total_optical':sum(retained),
    }


def trace_time(trace):
    frames=trace['frames']
    marks={}
    for frame in frames:
        info=marks.setdefault(frame['humidity'],{'first':frame['tick'],'last':frame['tick'],'reads':0})
        info['reads']+=1
        info['last']=frame['tick']
    return {'trace':trace['id'],'trajectory':[
        {'humidity':mark,**view} for mark,view in sorted(marks.items())]}


def witness_match(trace,request):
    """Compare a second instrument's manual readings with recorded ticks."""
    fields(request,('positions',))
    observed={frame['tick']:frame for frame in trace['frames']}
    recorded=set()
    rows=[]
    for item in array(request['positions'],'witness positions',1,128):
        fields(item,('tick','humidity'))
        tick=integer(item['tick'],'instrument tick',0,10**9)
        humidity=integer(item['humidity'],'witness humidity',0,10**6)
        if tick in recorded:
            raise ValueError('witness cannot repeat a tick')
        recorded.add(tick)
        source=observed.get(tick)
        value=source['humidity'] if source is not None else None
        rows.append({'tick':tick,'witness':humidity,'instrument':value,'agrees':humidity==value})
    return {'trace':trace['id'],'comparisons':rows,'matched':sum(row['agrees'] for row in rows)}


def matching_gauge(trace,request):
    fields(request,('gauge','cartridge_digest'))
    if request['gauge']!=trace['gauge']:
        raise ValueError('inspection requested a different gauge')
    if request['cartridge_digest']!=trace['cartridge_digest']:
        raise ValueError('inspection requested a different cartridge')
    now=trace['frames'][-1]
    return {'trace':trace['id'],'specimen':trace['subject'],'job':trace['job'],
            'ending_tick':now['tick'],'ending_humidity':now['humidity'],'ending_optical':now['optical']}
