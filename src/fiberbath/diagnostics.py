"""Exercise real data validation and readback at workstation scale."""
from math import ceil
from random import Random
from time import perf_counter_ns
import tracemalloc

from .rack.service import read as rack_from
from .sweep.service import compare,overview,read


def work_order():
    return {'id':'work','gauge':'optical-a','reference':'proof-a','grid':[0,1,4,6],
            'low':0,'high':10,'runup':3,
            'uses':[{'id':'test','goal':5,'office':'inspection','medium':'lens-strip'}]}


def collection(cycles):
    return {'id':'first','gauge':'optical-a','reference':'proof-a','readings':[
        {'cycle':f'rep-{cycle}','direction':direction,'point':x,'optical':10+((cycle+x)%3),'estimate':12}
        for cycle in range(cycles) for direction in ('rising','falling') for x in (0,1,4,6)]}


def demo(desk):
    desk.register(work_order())
    desk.call('sweep','work',payload=collection(3))
    desk.call('certificate','work',payload={'id':'card','sweep':'first','reader':'exhibit-lab',
                                             'difference':[0,1],'serial':'inspection-record-1'})
    shift=desk.call('install','work',payload={'id':'shift','certificate':'card','cartridge':'type-a',
                                             'direction':'rising','operator':'lead'})
    desk.call('record','work','shift',{'id':'bench-run','job':'test','subject':'fibre-a',
        'gauge':'optical-a','cartridge_digest':shift['digest'],'frames':[
            {'tick':0,'humidity':0,'optical':11},
            {'tick':1,'humidity':3,'optical':12},
            {'tick':2,'humidity':5,'optical':13},
            {'tick':4,'humidity':5,'optical':13},
            {'tick':6,'humidity':5,'optical':13}]})
    strip=desk.call('dispatch','work','shift',{'id':'ticket','office':'inspection','trace':'bench-run'})
    ack=desk.call('verify','work','ticket',{'office':'inspection','digest':strip['digest'],'inspector':'receiving'})
    return {'ticket':strip,'ack':ack,'envelope':desk.call('envelope','work','shift'),
            'evidence':desk.call('marginals','work','first')}


def benchmark(size):
    if not 1 <= size <= 300_000:
        raise ValueError('benchmark rows outside supported range')
    catalog=rack_from(work_order())
    latencies=[]
    tracemalloc.start()
    started=perf_counter_ns()
    try:
        for index in range(0,size,512):
            block=collection(ceil(min(512,size-index)/8))
            block['readings']=block['readings'][:size-index]
            tick=perf_counter_ns()
            overview(catalog,read(block,catalog))
            latencies.append(perf_counter_ns()-tick)
        elapsed=perf_counter_ns()-started
        _,peak=tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    latencies.sort()
    return {'rows':size,'throughput':size*1e9/elapsed,'p95_ms':latencies[ceil(len(latencies)*.95)-1]/1e6,
            'peak_bytes':peak}


def fuzz(seed,runs):
    if not 1 <= runs <= 8000:
        raise ValueError('trial count outside supported range')
    generator=Random(seed)
    rack=rack_from(work_order())
    for index in range(runs):
        original=collection(generator.randint(1,11))
        ordered=read(original,rack)
        generator.shuffle(original['readings'])
        shuffled=read(original,rack)
        if ordered!=shuffled or not compare(rack,ordered,shuffled)['same_marginals']:
            raise RuntimeError(f'physical sweep order mismatch in trial {index}')
    return {'trials':runs,'seed':seed,'mismatches':0}
