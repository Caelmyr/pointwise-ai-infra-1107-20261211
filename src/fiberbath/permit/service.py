"""Inspect an installed cartridge and its engineering travel envelope."""
from fiberbath.rack.service import array,fields,integer,token

from .certification import attachment,register,seal_body


def install(rack,certificate,raw):
    item = register(rack,certificate,raw)
    manifest = item.wire()
    return {**manifest,'digest':seal_body(manifest)}


def travel_window(item):
    if item['direction'] == 'rising':
        return item['min']+item['runup'],item['max']
    return item['min'],item['max']-item['runup']


def cartridge_card(rack,item):
    minimum,maximum = travel_window(item)
    uses = []
    for use in rack.uses:
        distance = abs(item['seed']-use.goal)
        row = {'id':use.key,'goal':use.goal,'office':use.office,
               'available_from_seed':distance,'remaining':max(0,item['runup']-distance)}
        row['feasible'] = minimum <= use.goal <= maximum
        uses.append(row)
    return {'shift':item['id'],'direction':item['direction'],'cartridge':item['stamp'],
            'digest':item['digest'],'rated_window':[minimum,maximum],'uses':uses}


def targets(item,raw):
    fields(raw,('humidity',))
    values = array(raw['humidity'],'humidity set',1,256)
    lo,hi = travel_window(item)
    rows = []
    for value in values:
        tested = integer(value,'target humidity',item['min'],item['max'])
        rows.append({'mark':tested,'distance':abs(tested-item['seed']),'within':lo<=tested<=hi})
    return {'shift':item['id'],'fits':all(row['within'] for row in rows),'targets':rows}


def installation_list(entries,rack,request):
    fields(request,(),('operator',))
    operator = request.get('operator')
    if operator is not None:
        operator = token(operator,'operator')
    selected = [cartridge_card(rack,entry) for entry in entries if operator is None or entry['operator']==operator]
    return {'lot':rack.lot,'installations':selected}


def certificate_summary(certificate, sweep_inventory):
    return {
        'id':certificate['id'],
        'sweep':certificate['sweep'],
        'lab':certificate['reader'],
        'reference_serial':certificate['serial'],
        'reported_difference':certificate['difference'],
        'manifest_counts':{
            'registered':sweep_inventory['registered_cycles'],
            'complete':sweep_inventory['complete_cycles'],
        },
    }


def inspection_round(rack, cartridge, request):
    fields(request, ('uses',))
    jobs = array(request['uses'],'request list',1,len(rack.uses))
    identifiers=[token(key,'use') for key in jobs]
    if len(identifiers)!=len(set(identifiers)):
        raise ValueError('a use may appear only once in the comparison')
    indexed={row['id']:row for row in cartridge_card(rack,cartridge)['uses']}
    slots=[]
    for key in identifiers:
        job=indexed[key]
        outcome='within-window' if job['feasible'] else 'insufficient-base-distance'
        slots.append({**job,'status':outcome})
    return {'shift':cartridge['id'],'direction':cartridge['direction'],'planned':slots,
            'min_distance':cartridge['runup'],'base':cartridge['seed']}


CARTRIDGE_FINGERPRINT_FIELDS = (
    'id', 'lot', 'evidence', 'sweep', 'stamp', 'operator', 'direction',
    'seed', 'min', 'max', 'runup',
)


def cartridge_fingerprint(item):
    """Seal the physical cartridge manifest; opening bindings are not part of it."""
    manifest = {key: item[key] for key in CARTRIDGE_FINGERPRINT_FIELDS if key in item}
    return seal_body(manifest)


def mounted_mark(item):
    return {'shift':item['id'],'serial':item['stamp'],'bounds':[item['min'],item['max']],
            'confirmed':cartridge_fingerprint(item)==item['digest'],'expected_base':item['seed']}


def paired_envelopes(rack,installed):
    """Show the installed direction and the maintenance alternative separately."""
    current = installed['direction']
    other = 'falling' if current=='rising' else 'rising'
    alternative = {**installed,'direction':other,'seed':rack.high if other=='falling' else rack.low}
    a=cartridge_card(rack,installed)
    b=cartridge_card(rack,alternative)
    adopt={row['id'] for row in a['uses'] if row['feasible']}
    maintenance={row['id'] for row in b['uses'] if row['feasible']}
    return {'shift':installed['id'],'current':current,'current_window':a['rated_window'],
            'alternative':other,'alternative_window':b['rated_window'],
            'only_on_mounted_cartridge':sorted(adopt-maintenance),
            'only_after_cartridge_replacement':sorted(maintenance-adopt),
            'both_after_equilibration':sorted(adopt&maintenance),
            'outside_both_windows':sorted({job.key for job in rack.uses}-(adopt|maintenance))}


def permit_register(certificate,installed):
    used=[item for item in installed if item['evidence']==certificate['id']]
    return {'certificate':certificate['id'],'sweep':certificate['sweep'],'reader':certificate['reader'],
            'cartridges':[{'serial':item['stamp'],'shift':item['id'],'direction':item['direction'],
                           'digest':item['digest']} for item in used]}


def receipt_range(item,rack):
    low,high=travel_window(item)
    excluded=[{'job':use.key,'requested':use.goal,'nearest':min(max(use.goal,low),high)}
              for use in rack.uses if not low<=use.goal<=high]
    return {'shift':item['id'],'rated':[low,high],'out_of_range':excluded,
            'maximum_residual_distance':max((abs(row['requested']-row['nearest']) for row in excluded),default=0)}
