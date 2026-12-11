"""Device write actions and conditions of custody."""
from fiberbath.chamber.service import record,verify_endpoint
from fiberbath.chamber.qualify import merge_frames,require_ticket_qualification
from fiberbath.chamber.trace import read_frames
from fiberbath.journal.service import stored_record
from fiberbath.parcel.service import countersign,packing
from fiberbath.permit.certification import open_register
from fiberbath.permit.service import attachment,install,seal_body
from fiberbath.rack.service import fields,token
from fiberbath.sweep.loopgap import assert_shift_permitted,loop_report
from fiberbath.sweep.service import read


def sweep(session,rack,key,payload):
    return session.seal(rack.lot,'sweep',read(payload,rack).wire())


def _read_sweep(session,rack,key):
    return read(session.find(rack.lot,'sweep',token(key,'sweep')),rack)


def certificate(session,rack,key,payload):
    fields(payload,('id','sweep','reader','difference','serial'))
    inspected = _read_sweep(session,rack,payload['sweep'])
    material = attachment(payload,inspected)
    return session.seal(rack.lot,'certificate',material.wire(),once=material.serial)


def installation(session,rack,key,payload):
    fields(payload,('id','certificate','cartridge','direction','operator'))
    seen = session.find(rack.lot,'certificate',token(payload['certificate'],'certificate'))
    return session.seal(rack.lot,'shift',install(rack,seen,payload),once='chamber')


def open_shift(session,rack,key,payload):
    """Open a direction shift directly from a registered, qualified sweep.

    The permission computation and the binding to the immutable sweep original
    (including its original predictions) happen before any journal write, so a
    rejected opening can never occupy the single chamber shift claim.
    """
    fields(payload,('id','sweep','cartridge','direction','operator'))
    sweep_id = token(payload['sweep'],'sweep')
    stored_sweep = stored_record(session,rack.lot,'sweep',sweep_id)
    evidence = read(stored_sweep['data'],rack)
    report = loop_report(rack,evidence)
    assert_shift_permitted(report,payload['direction'])

    cartridge = open_register(rack,payload,sweep_id)
    manifest = cartridge.wire()
    digest = seal_body(manifest)
    body = {
        **manifest,
        'digest': digest,
        'opening': {
            'basis': 'residual-loop',
            'sweep': sweep_id,
            'sweep_fingerprint': stored_sweep['fingerprint'],
            'sweep_generation': stored_sweep['generation'],
            'report': report,
        },
    }
    return session.seal(rack.lot,'shift',body,once='chamber')


def excursion(session,rack,key,payload):
    mounted = session.find(rack.lot,'shift',key)
    stored = record(rack,mounted,payload)
    return session.seal(rack.lot,'trace',stored)


def add_supplement(session,rack,key,payload):
    """Archive missed cache frames for an existing original trace.

    The supplement inherits shift, specimen, job, gauge, cartridge and the
    original tick clock from the referenced trace.  Frames must lie inside the
    original first/last tick span and cannot reuse an existing tick.
    """
    fields(payload,('id','frames'),('trace',))
    trace_id = token(key,'trace')
    if payload.get('trace') is not None and token(payload['trace'],'trace') != trace_id:
        raise ValueError('supplement must reference the path original trace')
    original = session.find(rack.lot,'trace',trace_id)
    frames = read_frames(payload['frames'],rack.low,rack.high)

    occupied = {frame['tick'] for frame in original['frames']}
    for other in session.list(rack.lot,'supplement'):
        if other.get('trace') == trace_id:
            occupied.update(frame['tick'] for frame in other.get('frames', []))

    first_tick = original['frames'][0]['tick']
    last_tick = original['frames'][-1]['tick']
    stored_frames = []
    for frame in frames:
        if not first_tick <= frame.tick <= last_tick:
            raise ValueError('cached frame must lie between the original trace first and last tick')
        if frame.tick in occupied:
            raise ValueError('supplement cannot replace an existing reading at the same tick')
        occupied.add(frame.tick)
        stored_frames.append(frame.wire())

    body = {
        'id': token(payload['id'],'supplement'),
        'kind': 'cache-supplement',
        'trace': trace_id,
        'shift': original['shift'],
        'job': original['job'],
        'subject': original['subject'],
        'gauge': original['gauge'],
        'cartridge_digest': original['cartridge_digest'],
        'tick_clock': 'original',
        'frames': stored_frames,
    }
    return session.seal(rack.lot,'supplement',body)


def parcel(session,rack,key,payload):
    fields(payload,('id','office','trace'))
    mounted = session.find(rack.lot,'shift',key)
    trace_id = token(payload['trace'],'trace')
    evidence = session.find(rack.lot,'trace',trace_id)
    sample = verify_endpoint(rack,mounted,evidence)

    supplements = [item for item in session.list(rack.lot,'supplement')
                   if item.get('trace') == trace_id]
    merged = merge_frames(evidence,supplements)
    verdict = require_ticket_qualification(rack,mounted,evidence,frames=merged)
    evidence_records = [{'collection':'trace','id':evidence['id']}]
    evidence_records.extend({'collection':'supplement','id':item['id']} for item in supplements)

    item = packing(rack,mounted,evidence,sample,payload,
                   verdict=verdict,evidence_records=evidence_records)
    return session.seal(rack.lot,'parcel',item,once=item['specimen'])


def confirm(session,rack,key,payload):
    ticket = session.find(rack.lot,'parcel',key)
    return session.seal(rack.lot,'ack',countersign(ticket,payload))


ACTIONS = {'sweep':sweep,'certificate':certificate,'install':installation,'open':open_shift,
           'open-shift':open_shift,
           'record':excursion,'supplement':add_supplement,'backfill':add_supplement,
           'cache-frames':add_supplement,
           'dispatch':parcel,'verify':confirm}
