"""A single operation facade serves physical records to both entry points."""
from fiberbath.chamber.service import extrema,instrument_clock,matching_gauge,mark_photos,motion_report,photo_series,trace_span,trace_time,witness_match
from fiberbath.chamber.qualify import merge_frames,ticket_qualification
from fiberbath.journal.contracts import Unknown
from fiberbath.journal.service import Ledger,association,inventory,kind_sizes,stored_record,verify_generation
from fiberbath.parcel.service import (backup_label,checklist,custody,delivery_view,destination_load,handout,material_manifest,office_summary,trace_receipts)
from fiberbath.permit.service import cartridge_card,certificate_summary,installation_list,inspection_round,mounted_mark,paired_envelopes,permit_register,receipt_range,targets
from fiberbath.rack.service import (anchor_check,coupon_totals,engineering_ranges,fields,grid_map,integer,lot_card,read,
                                 requester_sheet,select_jobs,token,use_register)
from fiberbath.sweep.service import (branch_export,compare,cycle_inventory,cycle_sheet,instrument_register,loop_report,missing_intervals,
                                   overview,preset_index,read as read_sweep)

from .actions import ACTIONS


def _history(session,rack,payload):
    fields(payload,(),('after','limit'))
    after = integer(payload.get('after',0),'after generation',0,10**9)
    limit = integer(payload.get('limit',25),'history limit',1,100)
    return {'lot':rack.lot,'after':after,'rows':session.content_history(rack.lot,after,limit)}


def _confirmation(session,lot,key):
    try:
        return session.find(lot,'ack',key)
    except Unknown:
        return None


def views(session,rack,action,key,payload):
    lot = rack.lot

    def fetch(kind):
        return session.find(lot,kind,key)

    def sweep():
        return read_sweep(fetch('sweep'),rack)

    def against():
        fields(payload,('other',))
        other = token(payload['other'],'other sweep')
        return read_sweep(session.find(lot,'sweep',other),rack)

    def deliveries(view):
        return view(session.list(lot,'parcel'),session.list(lot,'ack'))

    def certificate():
        attachment=fetch('certificate')
        inspected=read_sweep(session.find(lot,'sweep',attachment['sweep']),rack)
        return certificate_summary(attachment,cycle_inventory(rack,inspected))

    def journal_entry():
        fields(payload,('collection','key'))
        return stored_record(session,lot,token(payload['collection'],'collection'),token(payload['key'],'record'))

    def journal_generation():
        fields(payload,('number',))
        return verify_generation(session,lot,integer(payload['number'],'generation',0,10**9))

    def journal_link():
        fields(payload,('first','second'))
        for record in (payload['first'],payload['second']):
            fields(record,('collection','key'))
            token(record['collection'],'collection')
            token(record['key'],'record')
        return association(session,lot,payload['first'],payload['second'])

    mapping = {
        'floor-status':lambda:floor_status(session,rack,fetch('shift')),
        'receipt-range':lambda:receipt_range(fetch('shift'),rack),
        'gauge-match':lambda:matching_gauge(fetch('trace'),payload),
        'coupons':lambda:coupon_totals(rack),
        'survey':lambda:preset_index(rack,sweep(),payload),
        'permit-use':lambda:permit_register(fetch('certificate'),session.list(lot,'shift')),
        'envelope-compare':lambda:paired_envelopes(rack,fetch('shift')),
        'witness-check':lambda:witness_match(fetch('trace'),payload),
        'destination-load':lambda:deliveries(lambda parcels,acks:destination_load(parcels,acks,payload)),
        'journal-link':journal_link,
        'requester':lambda:requester_sheet(rack,payload),
        'check-grid':lambda:anchor_check(rack,payload),
        'instrument':lambda:instrument_register(rack,sweep()),
        'gaps':lambda:missing_intervals(rack,sweep()),
        'mark':lambda:mounted_mark(fetch('shift')),
        'round':lambda:inspection_round(rack,fetch('shift'),payload),
        'certificate-card':certificate,
        'extrema':lambda:extrema(fetch('trace')),
        'time-by-mark':lambda:trace_time(fetch('trace')),
        'sample-clock':lambda:instrument_clock(fetch('trace'),payload),
        'mark-photos':lambda:mark_photos(fetch('trace'),payload),
        'office-status':lambda:deliveries(lambda parcels,acks:office_summary(parcels,acks,payload)),
        'materials':lambda:deliveries(lambda parcels,acks:material_manifest(parcels,acks,rack)),
        'source-audit':lambda:trace_receipts(session.list(lot,'parcel'),session.list(lot,'trace'),
                                             session.list(lot,'supplement')),
        'journal-size':lambda:kind_sizes(session,lot),
        'journal-entry':journal_entry,
        'journal-generation':journal_generation,
        'card':lambda:lot_card(rack),
        'uses':lambda:use_register(rack),
        'grid':lambda:grid_map(rack),
        'range':lambda:engineering_ranges(rack,payload),
        'manifest':lambda:select_jobs(rack,payload),
        'marginals':lambda:overview(rack,sweep()),
        'cycles':lambda:cycle_inventory(rack,sweep()),
        'loop':lambda:loop_report(rack,sweep()),
        'loop-gap':lambda:loop_report(rack,sweep()),
        'loop-report':lambda:loop_report(rack,sweep()),
        'board':lambda:shift_board(rack,fetch('shift'),
                                   session.list(lot,'trace'),session.list(lot,'parcel'),
                                   session.list(lot,'ack'),session.list(lot,'supplement')),
        'shift-board':lambda:shift_board(rack,fetch('shift'),
                                         session.list(lot,'trace'),session.list(lot,'parcel'),
                                         session.list(lot,'ack'),session.list(lot,'supplement')),
        'supplements':lambda:supplement_view(session,rack,key),
        'cache':lambda:supplement_view(session,rack,key),
        'cycle-sheet':lambda:cycle_sheet(rack,sweep()),
        'compare':lambda:compare(rack,sweep(),against()),
        'branch':lambda:branch_export(rack,sweep(),payload),
        'shift':lambda:fetch('shift'),
        'envelope':lambda:cartridge_card(rack,fetch('shift')),
        'installations':lambda:installation_list(session.list(lot,'shift'),rack,payload),
        'targets':lambda:targets(fetch('shift'),payload),
        'motion':lambda:motion_report(rack,fetch('shift'),payload),
        'trace':lambda:fetch('trace'),
        'trace-span':lambda:trace_span(fetch('trace')),
        'photos':lambda:photo_series(fetch('trace'),payload),
        'ticket':lambda:fetch('parcel'),
        'label.txt':lambda:backup_label(fetch('parcel')),
        'checklist':lambda:checklist(fetch('parcel'),_confirmation(session,lot,key)),
        'deliveries.csv':lambda:deliveries(handout),
        'custody':lambda:deliveries(custody),
        'delivery-page':lambda:deliveries(lambda parcels,acks:delivery_view(parcels,acks,payload)),
        'history':lambda:_history(session,rack,payload),
        'inventory':lambda:inventory(session,lot),
    }
    return mapping[action]()


class Workbench:
    def __init__(self,path):
        self.ledger=Ledger(path)

    def register(self,raw):
        rack=read(raw)
        with self.ledger.session(write=True) as ledger:
            return ledger.seal(rack.lot,'rack',rack.wire())

    def list(self):
        with self.ledger.session() as ledger:
            return {'lots':ledger.known_lots()}

    def call(self,action,lot,key=None,payload=None):
        lot=token(lot,'lot')
        if key is not None:
            key=token(key,'record')
        mutable=action in ACTIONS
        with self.ledger.session(write=mutable) as ledger:
            rack=read(ledger.find(lot,'rack',lot))
            if mutable:
                return ACTIONS[action](ledger,rack,key,payload)
            return views(ledger,rack,action,key,payload)


def floor_status(ledger,rack,shift):
    """Review deliveries and the pending physical jobs on this installation."""
    by_job={job.key:{'measurements':0,'issued':[],'accepted':[]} for job in rack.uses}
    for trace in ledger.list(rack.lot,'trace'):
        if trace['shift']==shift['id']:
            by_job[trace['job']]['measurements']+=1
    acknowledged={item['id'] for item in ledger.list(rack.lot,'ack')}
    for ticket in ledger.list(rack.lot,'parcel'):
        if ticket['shift']!=shift['id']:
            continue
        job=by_job[ticket['job']]
        job['issued'].append(ticket['id'])
        if ticket['id'] in acknowledged:
            job['accepted'].append(ticket['id'])
    return {'shift':shift['id'],'generation':ledger.revision(rack.lot),
            'jobs':[{'id':name,**counts} for name,counts in by_job.items()]}


def supplement_view(session,rack,trace_id):
    """Read back an original trace, its cache supplements and current gate."""
    original = session.find(rack.lot,'trace',token(trace_id,'trace'))
    supplements = [item for item in session.list(rack.lot,'supplement')
                   if item.get('trace') == trace_id]
    mounted = session.find(rack.lot,'shift',original['shift'])
    frames = merge_frames(original,supplements)
    qualification = ticket_qualification(rack,mounted,original,frames=frames)
    return {'trace':trace_id,'shift':original['shift'],'subject':original['subject'],
            'job':original['job'],'cartridge_digest':original['cartridge_digest'],
            'original_frames':original['frames'],'supplements':supplements,
            'merged_frames':frames,'ticket_qualification':qualification}


def shift_board(rack,shift,traces,tickets,acks,supplements):
    """Duty-officer reconciliation: what this shift actually delivered vs waits."""
    acknowledged = {item['id'] for item in acks}
    card = cartridge_card(rack,shift)
    plan = {row['id']: row for row in card['uses']}
    tickets_by_job = {}
    for ticket in tickets:
        if ticket['shift'] == shift['id']:
            tickets_by_job.setdefault(ticket['job'], []).append(ticket)
    supplements_by_trace = {}
    for supplement in supplements:
        supplements_by_trace.setdefault(supplement.get('trace'), []).append(supplement)

    other_direction = 'falling' if shift['direction'] == 'rising' else 'rising'
    other_seed = rack.high if other_direction == 'falling' else rack.low
    other_item = {**shift,'direction':other_direction,'seed':other_seed}
    other_window = cartridge_card(rack,other_item)['rated_window']

    rows = []
    for use in rack.uses:
        planned = plan[use.key]
        job_tickets = tickets_by_job.get(use.key, [])
        issued = [ticket['id'] for ticket in job_tickets]
        accepted = [ticket['id'] for ticket in job_tickets if ticket['id'] in acknowledged]
        job_traces = [trace for trace in traces
                      if trace['shift'] == shift['id'] and trace['job'] == use.key]
        trace_views = []
        for trace in job_traces:
            refs = supplements_by_trace.get(trace['id'], [])
            verdict = ticket_qualification(
                rack,shift,trace,frames=merge_frames(trace,refs),supplements=refs)
            trace_views.append({'trace':trace['id'],'subject':trace['subject'],
                                'supplements':[item['id'] for item in refs],
                                'qualification_passed':verdict['passed'],
                                'reasons':verdict['reasons']})
        if accepted:
            status = 'accepted'
            reason = None
        elif issued:
            status = 'issued_pending_signature'
            reason = None
        elif not planned['feasible']:
            status = 'waiting_other_shift'
            reason = {
                'code': 'base_distance_below_runup',
                'detail': (f"{use.key} goal {use.goal} is {planned['available_from_seed']} "
                          f"grid units from the {shift['direction']} base bed {shift['seed']}; "
                          f"the final oriented leg must cover {shift['runup']} units"),
                'distance': planned['available_from_seed'],
                'required_runup': shift['runup'],
                'mounted_window': card['rated_window'],
                'alternative_direction': other_direction,
                'alternative_base': other_seed,
                'alternative_window': other_window,
            }
        else:
            status = 'waiting_evidence'
            failed = [view for view in trace_views if not view['qualification_passed']]
            reason = {'code': 'no_qualified_trace',
                      'detail': 'goal lies in the rated window but no recorded trace passed '
                                'motion and terminal stable-humidity gates',
                      'trace_checks': failed}
        rows.append({'job':use.key,'goal':use.goal,'office':use.office,'medium':use.medium,
                     'feasible_on_mounted_cartridge':planned['feasible'],
                     'distance_from_base':planned['available_from_seed'],
                     'required_runup':shift['runup'],
                     'status':status,'reason':reason,
                     'tickets':issued,'accepted':accepted,'traces':trace_views})

    offices = []
    for office in sorted({use.office for use in rack.uses}):
        office_rows = [row for row in rows if row['office'] == office]
        offices.append({
            'office':office,
            'issued':[ticket for row in office_rows for ticket in row['tickets']],
            'accepted':[ticket for row in office_rows for ticket in row['accepted']],
            'waiting':[{'job':row['job'],'status':row['status'],'reason':row['reason']}
                       for row in office_rows if not row['accepted'] and not row['tickets']],
        })
    return {'shift':shift['id'],'direction':shift['direction'],'cartridge_digest':shift['digest'],
            'base':shift['seed'],'runup':shift['runup'],'rated_window':card['rated_window'],
            'opening_basis':(shift.get('opening') or {}).get('basis'),
            'sweep':(shift.get('opening') or {}).get('sweep',shift.get('sweep')),
            'jobs':rows,'offices':offices}
