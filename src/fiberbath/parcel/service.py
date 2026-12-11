"""Manifest, label and acceptance views used by a receiving office."""
import csv
import io

from fiberbath.rack.service import fields,integer,token

from .dispatch import backup_label,countersign,packing


def handout(tickets,acks):
    output=io.StringIO(newline='')
    writer=csv.writer(output,lineterminator='\n')
    writer.writerow(('ticket','shift','office','job','strip','humidity','optical','ack','digest'))
    accepted={row['id'] for row in acks}
    for row in tickets:
        writer.writerow((row['id'],row['shift'],row['office'],row['job'],row['specimen'],
                         row['label']['humidity'],row['label']['optical'],int(row['id'] in accepted),row['digest']))
    return output.getvalue()


def delivery_view(tickets,acks,raw):
    fields(raw,('office',),('after','limit'))
    office=token(raw['office'],'office')
    after=raw.get('after')
    if after is not None:
        after=token(after,'after ticket')
    limit=integer(raw.get('limit',30),'limit',1,96)
    accepted={row['id'] for row in acks}
    selected=[x for x in tickets if x['office']==office and (after is None or x['id']>after)]
    rows=[{'ticket':row['id'],'ack':row['id'] in accepted,'specimen':row['specimen'],'job':row['job'],
           'optical':row['label']['optical']} for row in selected[:limit]]
    return {'office':office,'deliveries':rows,'cursor':rows[-1]['ticket'] if len(selected)>limit else None}


def custody(tickets,acks):
    seen={row['id'] for row in acks}
    groups={}
    for item in tickets:
        group=groups.setdefault(item['office'],{'issued':0,'accepted':0,'numbers':[]})
        group['issued']+=1
        group['accepted']+=item['id'] in seen
        group['numbers'].append(item['label']['optical'])
    rows=[]
    for office,data in sorted(groups.items()):
        nums=data.pop('numbers')
        rows.append({'office':office,**data,'extent':[min(nums),max(nums)]})
    return rows


def checklist(receipt,ack=None):
    return {'ticket':receipt['id'],'office':receipt['office'],'strip':receipt['specimen'],
            'ready_to_confirm':ack is None,'terminal_condition':receipt['label'],
            'inspector':ack['inspector'] if ack else None,
            'content_digest':receipt['digest']}


def office_summary(tickets,acks,request):
    fields(request,('office',),('shift',))
    office=token(request['office'],'office')
    shift=request.get('shift')
    if shift is not None:
        shift=token(shift,'shift')
    signed={ack['id']:ack for ack in acks}
    pending=[]
    inspectors={}
    distributed=[]
    for row in tickets:
        if row['office']!=office or (shift is not None and shift!=row['shift']):
            continue
        distributed.append(row['specimen'])
        acceptance=signed.get(row['id'])
        if acceptance is None:
            pending.append(row['id'])
        else:
            reviewer=acceptance['inspector']
            inspectors[reviewer]=inspectors.get(reviewer,0)+1
    return {'office':office,'shift':shift,'specimens':distributed,'pending':pending,'accepted_by':inspectors}


def material_manifest(tickets,acks,rack):
    inspections={entry['id'] for entry in acks}
    groups={}
    for receipt in tickets:
        medium=rack.lookup(receipt['job']).medium
        display=groups.setdefault(medium,{'labels':[],'unconfirmed':[],'min_index':None,'max_index':None})
        display['labels'].append(receipt['specimen'])
        if receipt['id'] not in inspections:
            display['unconfirmed'].append(receipt['id'])
        signal=receipt['label']['optical']
        lo,hi=display['min_index'],display['max_index']
        display['min_index']=signal if lo is None else min(signal,lo)
        display['max_index']=signal if hi is None else max(signal,hi)
    return {'materials':[{'medium':key,**groups[key]} for key in sorted(groups)]}


def trace_receipts(tickets,traces,supplements=()):
    recorded={entry['id']:entry for entry in traces}
    supplements_by_trace={}
    for item in supplements:
        supplements_by_trace.setdefault(item.get('trace'),[]).append(item['id'])
    manifest=[]
    for ticket in tickets:
        observed=recorded.get(ticket['trace'])
        same_source=bool(observed and observed['subject']==ticket['specimen']
                         and observed['cartridge_digest']==ticket['cartridge_digest'])
        truth=observed['frames'][-1] if same_source else None
        manifest.append({
            'ticket':ticket['id'],'trace':ticket['trace'],'source_matched':same_source,
            'supplements':supplements_by_trace.get(ticket['trace'],[]),
            'evidence_records':ticket.get('evidence_records',
                                          [{'collection':'trace','id':ticket['trace']}]),
            'terminal_matches':bool(truth and truth['tick']==ticket['label']['tick']
                                    and truth['humidity']==ticket['label']['humidity']
                                    and truth['optical']==ticket['label']['optical']),
        })
    return manifest


def destination_load(tickets,acks,request):
    fields(request,(),('accepted_only',))
    accepted_only=request.get('accepted_only',False)
    if type(accepted_only) is not bool:
        raise ValueError('accepted_only must be a boolean')
    known={entry['id'] for entry in acks}
    grouped={}
    for ticket in tickets:
        signed=ticket['id'] in known
        if accepted_only and not signed:
            continue
        identity=ticket['office'],ticket['label']['humidity']
        group=grouped.setdefault(identity,{'issued':0,'verified':0,'signal_sum':0})
        group['issued']+=1
        group['verified']+=signed
        group['signal_sum']+=ticket['label']['optical']
    return {'destination_load':[{'office':r,'humidity':h,**grouped[r,h]} for r,h in sorted(grouped)]}
