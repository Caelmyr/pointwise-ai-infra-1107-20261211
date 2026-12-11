"""Read the instrument's true cartridge fingerprint and optical samples."""
from fiberbath.rack.contracts import MAX_SIGNAL
from fiberbath.rack.service import array,fields,integer,token

from .contracts import Excursion,Frame,MAX_FRAMES,MAX_TICK


def read_frames(raw,minimum,maximum):
    frames = []
    for item in array(raw,'instrument frames',2,MAX_FRAMES):
        fields(item,('tick','humidity','optical'))
        frame = Frame(integer(item['tick'],'instrument tick',0,MAX_TICK),
                      integer(item['humidity'],'actual humidity',minimum,maximum),
                      integer(item['optical'],'observed optical index',-MAX_SIGNAL,MAX_SIGNAL))
        if frames and frames[-1].tick >= frame.tick:
            raise ValueError('instrument ticks must increase in physical order')
        frames.append(frame)
    return tuple(frames)


def decode(rack,item,body):
    fields(body,('id','job','subject','gauge','cartridge_digest','frames'))
    if body['gauge'] != rack.gauge:
        raise ValueError('trace is from a different gauge')
    if body['cartridge_digest'] != item['digest']:
        raise ValueError('trace identifies a different mounted cartridge')
    job = rack.lookup(token(body['job'],'job'))
    frames = read_frames(body['frames'],rack.low,rack.high)
    if frames[0].humidity != item['seed']:
        raise ValueError('specimen did not start from the cartridge base bed')
    return Excursion(token(body['id'],'trace'),job.key,token(body['subject'],'specimen'),
                     rack.gauge,item['digest'],frames)


def intervals(frames):
    return [(a,b) for a,b in zip(frames,frames[1:])]
