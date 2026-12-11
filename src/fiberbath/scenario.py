"""Reproducible FiberBath narrative: loop diagnostics, one-cartridge strategy,
evidence break, cold-restart cache backfill and actual delivery.

Runs against a temporary SQLite journal by default so the command is safe to
rerun; every claimed outcome is asserted and the structured transcript is
returned for the terminal/HTTP surface.
"""
import json
import shutil
import tempfile
from pathlib import Path

from .desk.service import Workbench
from .journal.contracts import Conflict
from .permit.service import mounted_mark

EXAMPLES = Path(__file__).resolve().parents[2] / 'examples'


def _example(name):
    return json.loads((EXAMPLES / f'{name}.json').read_text())


class Narrative:
    def __init__(self, root):
        self.root = Path(root)
        self.transcript = {'checks': [], 'stages': {}}

    def check(self, name, condition, detail=None):
        self.transcript['checks'].append({'name': name, 'ok': bool(condition), 'detail': detail})
        if not condition:
            raise AssertionError(f'scenario check failed: {name} ({detail})')

    def call(self, desk, action, lot='pellicle', key=None, body=None):
        return desk.call(action, lot, key, body)

    def run(self):
        self._diagnostics()
        self._main_shift()
        self._independent_station()
        self.transcript['ok'] = all(row['ok'] for row in self.transcript['checks'])
        return self.transcript

    def _diagnostics(self):
        desk = Workbench(self.root / 'main.sqlite3')
        desk.register(_example('lot'))
        reports = {}
        for name in ('calm', 'loop', 'weighted'):
            desk.call('sweep', 'pellicle', payload=_example(name))
            reports[name] = desk.call('loop', 'pellicle', name)
        self.transcript['stages']['loop_reports'] = reports

        calm = reports['calm']
        self.check('calm has two zero cycles',
                   [c['loop_difference'] for c in calm['cycles']] == [[0, 1], [0, 1]]
                   and calm['mean'] == [0, 1] and not calm['eligible'])
        loop = reports['loop']
        self.check('loop exact per-cycle gaps are 4/1',
                   [c['loop_difference'] for c in loop['cycles']] == [[4, 1], [4, 1]])
        self.check('loop exact mean is 4/1 and qualifies rising',
                   loop['mean'] == [4, 1] and loop['complete_cycles'] == 2
                   and loop['eligible'] and loop['authorized_direction'] == 'rising')
        weighted = reports['weighted']
        self.check('weighted non-uniform widths give 7/3',
                   [c['loop_difference'] for c in weighted['cycles']] == [[7, 3], [7, 3]]
                   and weighted['mean'] == [7, 3] and not weighted['eligible'])

        try:
            desk.call('open', 'pellicle', None,
                      {'id': 'calm-shift', 'sweep': 'calm', 'cartridge': 'calm-cart',
                       'direction': 'rising', 'operator': 'duty-officer'})
            self.check('calm opening is rejected', False)
        except ValueError as error:
            self.transcript['stages']['calm_open_error'] = str(error)
        inventory = desk.call('inventory', 'pellicle')
        self.check('rejected calm opening occupies no shift slot',
                   inventory['record_ids']['shift'] == [])
        self.main_desk = desk

    def _main_shift(self):
        desk = self.main_desk
        open_body = {'id': 'rise-class', 'sweep': 'loop', 'cartridge': 'cartridge-rise-01',
                     'direction': 'rising', 'operator': 'duty-officer'}
        shift = desk.call('open', 'pellicle', None, open_body)
        self.check('opening binds sweep original fingerprint and cartridge digest',
                   shift['opening']['sweep'] == 'loop'
                   and len(shift['opening']['sweep_fingerprint']) == 64
                   and len(shift['digest']) == 64
                   and mounted_mark(shift)['confirmed'] is True)
        self.transcript['stages']['main_shift'] = {
            'id': shift['id'], 'direction': shift['direction'],
            'digest': shift['digest'], 'sweep_fingerprint': shift['opening']['sweep_fingerprint'],
            'mean': shift['opening']['report']['mean']}

        damp_trace = {'id': 'damp-run-1', 'job': 'label-damp', 'subject': 'damp-strip-alpha-1',
                      'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
                      'frames': [
                          {'tick': 0, 'humidity': 0, 'optical': 120},
                          {'tick': 2, 'humidity': 2, 'optical': 122},
                          {'tick': 4, 'humidity': 4, 'optical': 124},
                          {'tick': 6, 'humidity': 6, 'optical': 126},
                          {'tick': 8, 'humidity': 8, 'optical': 128},
                          {'tick': 10, 'humidity': 8, 'optical': 128},
                          {'tick': 12, 'humidity': 8, 'optical': 128}]}
        control_trace = {'id': 'control-run-1', 'job': 'label-control',
                         'subject': 'control-strip-alpha-1', 'gauge': 'bench-h',
                         'cartridge_digest': shift['digest'],
                         'frames': [
                             {'tick': 0, 'humidity': 0, 'optical': 200},
                             {'tick': 1, 'humidity': 3, 'optical': 203},
                             {'tick': 2, 'humidity': 5, 'optical': 205},
                             {'tick': 4, 'humidity': 5, 'optical': 205},
                             {'tick': 6, 'humidity': 5, 'optical': 205},
                             {'tick': 8, 'humidity': 5, 'optical': 205}]}
        desk.call('record', 'pellicle', 'rise-class', damp_trace)
        desk.call('record', 'pellicle', 'rise-class', control_trace)

        damp_ticket = desk.call('dispatch', 'pellicle', 'rise-class',
                                {'id': 'ticket-damp-01', 'office': 'damp-desk',
                                 'trace': 'damp-run-1'})
        control_ticket = desk.call('dispatch', 'pellicle', 'rise-class',
                                   {'id': 'ticket-control-01', 'office': 'lab',
                                    'trace': 'control-run-1'})
        desk.call('verify', 'pellicle', 'ticket-damp-01',
                  {'office': 'damp-desk', 'digest': damp_ticket['digest'],
                   'inspector': 'damp-receiving'})
        desk.call('verify', 'pellicle', 'ticket-control-01',
                  {'office': 'lab', 'digest': control_ticket['digest'],
                   'inspector': 'lab-receiving'})

        board = desk.call('board', 'pellicle', 'rise-class')
        by_job = {row['job']: row for row in board['jobs']}
        self.check('damp strip actually delivered and signed at damp-desk',
                   by_job['label-damp']['status'] == 'accepted'
                   and by_job['label-damp']['accepted'] == ['ticket-damp-01'])
        self.check('control strip actually delivered and signed at lab',
                   by_job['label-control']['status'] == 'accepted'
                   and by_job['label-control']['accepted'] == ['ticket-control-01'])
        dry = by_job['label-dry']
        self.check('dry strip waits for the opposite shift with the physical reason',
                   dry['status'] == 'waiting_other_shift'
                   and dry['reason']['code'] == 'base_distance_below_runup'
                   and dry['reason']['distance'] == 2
                   and dry['reason']['alternative_direction'] == 'falling'
                   and dry['reason']['alternative_window'] == [0, 7])

        dry_office = desk.call('office-status', 'pellicle', None,
                               {'office': 'dry-desk', 'shift': 'rise-class'})
        damp_office = desk.call('office-status', 'pellicle', None,
                                {'office': 'damp-desk', 'shift': 'rise-class'})
        lab_office = desk.call('office-status', 'pellicle', None,
                               {'office': 'lab', 'shift': 'rise-class'})
        self.check('two custody desks reconcile independently',
                   dry_office['specimens'] == [] and dry_office['pending'] == []
                   and damp_office['specimens'] == ['damp-strip-alpha-1']
                   and damp_office['accepted_by'] == {'damp-receiving': 1}
                   and lab_office['specimens'] == ['control-strip-alpha-1']
                   and lab_office['accepted_by'] == {'lab-receiving': 1})
        self.transcript['stages']['main_board'] = board
        self.transcript['stages']['main_labels'] = {
            'damp': desk.call('label.txt', 'pellicle', 'ticket-damp-01'),
            'control': desk.call('label.txt', 'pellicle', 'ticket-control-01')}

        # Immutability / consumption checks on the issued main tickets.
        try:
            desk.call('dispatch', 'pellicle', 'rise-class',
                      {'id': 'ticket-damp-reissue', 'office': 'damp-desk',
                       'trace': 'damp-run-1'})
            self.check('same specimen cannot be re-issued under a new ticket number', False)
        except Conflict:
            self.transcript['stages']['reissue_same_specimen'] = 'conflict'
        for bad in (
            {'office': 'dry-desk', 'digest': damp_ticket['digest'], 'inspector': 'x'},
            {'office': 'damp-desk', 'digest': 'deadbeef', 'inspector': 'x'},
        ):
            try:
                desk.call('verify', 'pellicle', 'ticket-damp-01', bad)
                self.check('mismatched countersign is rejected', False)
            except ValueError:
                pass
        try:
            desk.call('verify', 'pellicle', 'ticket-damp-01',
                      {'office': 'damp-desk', 'digest': damp_ticket['digest'],
                       'inspector': 'damp-receiving'})
            self.check('duplicate countersign is rejected', False)
        except Conflict:
            self.transcript['stages']['duplicate_verify'] = 'conflict'
        reread = desk.call('ticket', 'pellicle', 'ticket-damp-01')
        self.check('signed ticket body is unchanged after rejected attempts',
                   reread['digest'] == damp_ticket['digest']
                   and reread['motion']['passed'] is not False
                   and reread['stable']['covered_interval'] == [8, 12])

    def _independent_station(self):
        path = self.root / 'station.sqlite3'
        station = Workbench(path)
        station.register(_example('lot'))
        station.call('sweep', 'pellicle', payload=_example('loop'))
        shift = station.call('open', 'pellicle', None,
                             {'id': 'ctrl-shift', 'sweep': 'loop',
                              'cartridge': 'cartridge-control-01', 'direction': 'rising',
                              'operator': 'station-operator'})
        broken = {'id': 'ctrl-raw', 'job': 'label-control', 'subject': 'control-spec-A',
                  'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
                  'frames': [
                      {'tick': 0, 'humidity': 0, 'optical': 10},
                      {'tick': 1, 'humidity': 3, 'optical': 13},
                      {'tick': 2, 'humidity': 5, 'optical': 15},
                      {'tick': 8, 'humidity': 5, 'optical': 15}]}
        station.call('record', 'pellicle', 'ctrl-shift', broken)
        rejected = None
        try:
            station.call('dispatch', 'pellicle', 'ctrl-shift',
                         {'id': 'ctrl-ticket-raw', 'office': 'lab', 'trace': 'ctrl-raw'})
        except ValueError as error:
            rejected = str(error)
        self.check('broken sampling evidence is refused although travel and endpoint pass',
                   rejected is not None and 'stable coverage' in rejected)
        self.check('refused dispatch leaves no parcel but keeps the raw trace',
                   station.call('inventory', 'pellicle')['record_ids']['parcel'] == []
                   and station.call('trace', 'pellicle', 'ctrl-raw')['id'] == 'ctrl-raw')
        self.transcript['stages']['broken_rejection'] = rejected

        # A complete independent retest with continuous support can be issued.
        retest = {'id': 'ctrl-retest', 'job': 'label-control', 'subject': 'control-spec-B',
                  'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
                  'frames': [{'tick': tick, 'humidity': humidity, 'optical': 15}
                             for tick, humidity in enumerate(
                                 [0, 2, 4, 5, 5, 5, 5, 5, 5])]}
        station.call('record', 'pellicle', 'ctrl-shift', retest)
        retest_ticket = station.call('dispatch', 'pellicle', 'ctrl-shift',
                                     {'id': 'ctrl-retest-ticket', 'office': 'lab',
                                      'trace': 'ctrl-retest'})
        station.call('verify', 'pellicle', 'ctrl-retest-ticket',
                     {'office': 'lab', 'digest': retest_ticket['digest'],
                      'inspector': 'lab-receiving'})
        self.check('complete continuous retest issues a ticket',
                   retest_ticket['stable']['covered_interval'] == [3, 8]
                   and retest_ticket['motion']['last_distance'] == 5)

        # Cold restart: a brand-new Workbench (new process in the shell script)
        # reopens the same SQLite journal and uploads the missed cache frames.
        reopened = Workbench(path)
        supplement = reopened.call('supplement', 'pellicle', 'ctrl-raw',
                                   {'id': 'cache-ticks-4-6', 'frames': [
                                       {'tick': 4, 'humidity': 5, 'optical': 15},
                                       {'tick': 6, 'humidity': 5, 'optical': 15}]})
        view = reopened.call('supplements', 'pellicle', 'ctrl-raw')
        self.check('supplement inherits the original identity and merges ticks',
                   supplement['shift'] == 'ctrl-shift'
                   and supplement['subject'] == 'control-spec-A'
                   and supplement['job'] == 'label-control'
                   and supplement['gauge'] == 'bench-h'
                   and supplement['cartridge_digest'] == shift['digest']
                   and [frame['tick'] for frame in view['merged_frames']] == [0, 1, 2, 4, 6, 8]
                   and view['ticket_qualification']['passed'] is True
                   and view['ticket_qualification']['stable']['covered_interval'] == [2, 8]
                   and view['ticket_qualification']['stable']['duration'] == 6
                   and view['ticket_qualification']['motion']['last_distance'] == 5)

        for bad_body, needle in (
            ({'id': 'bad-collision', 'frames': [
                {'tick': 2, 'humidity': 5, 'optical': 15},
                {'tick': 4, 'humidity': 5, 'optical': 15}]}, 'same tick'),
            ({'id': 'bad-span', 'frames': [
                {'tick': 9, 'humidity': 5, 'optical': 15},
                {'tick': 10, 'humidity': 5, 'optical': 15}]}, 'first and last tick'),
        ):
            try:
                reopened.call('supplement', 'pellicle', 'ctrl-raw', bad_body)
                self.check(f'illegal supplement rejected ({needle})', False)
            except ValueError as error:
                self.check(f'illegal supplement rejected ({needle})', needle in str(error))

        fixed_ticket = reopened.call('dispatch', 'pellicle', 'ctrl-shift',
                                     {'id': 'ctrl-ticket', 'office': 'lab',
                                      'trace': 'ctrl-raw'})
        reopened.call('verify', 'pellicle', 'ctrl-ticket',
                      {'office': 'lab', 'digest': fixed_ticket['digest'],
                       'inspector': 'lab-receiving'})
        self.check('original broken run becomes issuable after cache backfill',
                   fixed_ticket['id'] == 'ctrl-ticket'
                   and [row['id'] for row in fixed_ticket['evidence_records']]
                   == ['ctrl-raw', 'cache-ticks-4-6']
                   and fixed_ticket['stable']['covered_interval'] == [2, 8])
        self.transcript['stages']['backfilled_ticket'] = fixed_ticket
        self.transcript['stages']['backfilled_label'] = reopened.call(
            'label.txt', 'pellicle', 'ctrl-ticket')

        # Another cold readback of trace, supplement and signed ticket.
        readback = Workbench(path)
        read_trace = readback.call('trace', 'pellicle', 'ctrl-raw')
        read_supplements = readback.call('supplements', 'pellicle', 'ctrl-raw')
        read_ticket = readback.call('ticket', 'pellicle', 'ctrl-ticket')
        read_ack = readback.call('checklist', 'pellicle', 'ctrl-ticket')
        self.check('restart reads back trace, supplement and signed ticket',
                   read_trace['id'] == 'ctrl-raw'
                   and [item['id'] for item in read_supplements['supplements']]
                   == ['cache-ticks-4-6']
                   and read_ticket['digest'] == fixed_ticket['digest']
                   and read_ack['inspector'] == 'lab-receiving')


def run_scenario(journal_dir=None):
    owns_directory = journal_dir is None
    root = Path(journal_dir) if journal_dir else Path(tempfile.mkdtemp(prefix='fiberbath-scenario-'))
    root.mkdir(parents=True, exist_ok=True)
    narrative = Narrative(root)
    try:
        transcript = narrative.run()
        transcript['journal_dir'] = str(root)
        return transcript
    finally:
        if owns_directory:
            shutil.rmtree(root, ignore_errors=True)
