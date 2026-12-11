"""Release an actual conditioned test strip and seal its physical content."""
from fiberbath.permit.service import seal_body
from fiberbath.rack.service import fields,token

from .contracts import Issued


def packing(rack,mounted,trace,answer,raw,verdict=None,evidence_records=None):
    fields(raw,('id','office','trace'))
    job=rack.lookup(trace['job'])
    office=token(raw['office'],'office')
    if trace['id'] != raw['trace'] or job.office != office:
        raise ValueError('physical strip does not belong to the receiving office')
    if trace['subject']==rack.reference:
        raise ValueError('cannot dispatch the permanent reference as a product strip')
    if evidence_records is None:
        evidence_records = ({'collection':'trace','id':trace['id']},)
    issued = Issued(token(raw['id'],'ticket'),rack.lot,mounted['id'],job.key,trace['id'],
                    trace['subject'],office,answer,mounted['digest'],
                    motion=verdict['motion'] if verdict else None,
                    stable=verdict['stable'] if verdict else None,
                    evidence_records=tuple(evidence_records)).wire()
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
             f"Job {receipt['job']} goal {item.get('target', item['humidity'])}",
             f"Humidity {item['humidity']}",f"Observed index {item['optical']}",
             f"Poll {item['tick']}"]
    motion = receipt.get('motion')
    if motion:
        leg = motion.get('last_leg') or {}
        lines.append(
            f"Last directed leg {motion.get('last_direction')} "
            f"{motion.get('last_distance')} grid units "
            f"(required {motion.get('required_direction')} >= {motion.get('required_distance')}; "
            f"ticks {leg.get('start_tick')}..{leg.get('end_tick')})")
    stable = receipt.get('stable')
    if stable:
        interval = stable.get('covered_interval')
        lines.append(
            f"Terminal stable humidity at {stable['goal']}: ticks "
            f"{interval[0] if interval else 'none'}..{interval[1] if interval else 'none'} "
            f"({stable.get('duration')} beats; need {stable['required_beats']}, "
            f"adjacent gap <= {stable['max_pair_gap']})")
    lines.append(f"Cartridge shift {receipt['shift']} fingerprint {receipt['cartridge_digest']}")
    records = receipt.get('evidence_records') or [{'collection':'trace','id':receipt['trace']}]
    lines.append('Evidence records ' + ', '.join(
        f"{row.get('collection','trace')}:{row['id']}" for row in records))
    lines.append(f"SHA-256 {receipt['digest']}")
    return '\n'.join(lines)+'\n'
