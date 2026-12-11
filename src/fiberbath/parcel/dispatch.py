"""Release an actual conditioned test strip and seal its physical content."""
from fiberbath.permit.service import seal_body
from fiberbath.rack.service import fields,token

from .contracts import Issued


def packing(rack,mounted,trace,answer,raw):
    fields(raw,('id','office','trace'))
    job=rack.lookup(trace['job'])
    office=token(raw['office'],'office')
    if trace['id'] != raw['trace'] or job.office != office:
        raise ValueError('physical strip does not belong to the receiving office')
    if trace['subject']==rack.reference:
        raise ValueError('cannot dispatch the permanent reference as a product strip')
    issued = Issued(token(raw['id'],'ticket'),rack.lot,mounted['id'],job.key,trace['id'],
                    trace['subject'],office,answer,mounted['digest']).wire()
    return {**issued,'digest':seal_body(issued)}


def countersign(receipt,raw):
    fields(raw,('office','digest','inspector'))
    if raw['office'] != receipt['office'] or raw['digest'] != receipt['digest']:
        raise ValueError('acknowledgment does not identify this released strip')
    return {'id':receipt['id'],'office':receipt['office'],'digest':receipt['digest'],
            'inspector':token(raw['inspector'],'inspector'),'observed':receipt['label']['optical']}


def backup_label(receipt):
    item = receipt['label']
    lines = [f"Fiber strip {receipt['specimen']}",f"Destination {receipt['office']}",
             f"Humidity {item['humidity']}",f"Observed index {item['optical']}",
             f"Poll {item['tick']}",f"SHA-256 {receipt['digest']}"]
    return '\n'.join(lines)+'\n'
