"""Device write actions and conditions of custody."""
from fiberbath.chamber.service import record,verify_endpoint
from fiberbath.parcel.service import countersign,packing
from fiberbath.permit.service import attachment,install
from fiberbath.rack.service import fields,token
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


def excursion(session,rack,key,payload):
    mounted = session.find(rack.lot,'shift',key)
    stored = record(rack,mounted,payload)
    return session.seal(rack.lot,'trace',stored)


def parcel(session,rack,key,payload):
    fields(payload,('id','office','trace'))
    mounted = session.find(rack.lot,'shift',key)
    evidence = session.find(rack.lot,'trace',token(payload['trace'],'trace'))
    sample = verify_endpoint(rack,mounted,evidence)
    item = packing(rack,mounted,evidence,sample,payload)
    return session.seal(rack.lot,'parcel',item,once=item['specimen'])


def confirm(session,rack,key,payload):
    ticket = session.find(rack.lot,'parcel',key)
    return session.seal(rack.lot,'ack',countersign(ticket,payload))


ACTIONS = {'sweep':sweep,'certificate':certificate,'install':installation,'record':excursion,
           'dispatch':parcel,'verify':confirm}
