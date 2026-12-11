"""A single operation facade serves physical records to both entry points."""
from fiberbath.chamber.service import extrema,instrument_clock,matching_gauge,mark_photos,motion_report,photo_series,trace_span,trace_time,witness_match
from fiberbath.journal.contracts import Unknown
from fiberbath.journal.service import Ledger,association,inventory,kind_sizes,stored_record,verify_generation
from fiberbath.parcel.service import (backup_label,checklist,custody,delivery_view,destination_load,handout,material_manifest,office_summary,trace_receipts)
from fiberbath.permit.service import cartridge_card,certificate_summary,installation_list,inspection_round,mounted_mark,paired_envelopes,permit_register,receipt_range,targets
from fiberbath.rack.service import (anchor_check,coupon_totals,engineering_ranges,fields,grid_map,integer,lot_card,read,
                                 requester_sheet,select_jobs,token,use_register)
from fiberbath.sweep.service import (branch_export,compare,cycle_inventory,cycle_sheet,instrument_register,missing_intervals,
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
        'source-audit':lambda:trace_receipts(session.list(lot,'parcel'),session.list(lot,'trace')),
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
