from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fiberbath.desk.service import Workbench
from fiberbath.journal.contracts import Conflict
from fixtures import source


def broken_trace(shift_digest, subject='control-spec-A', trace_id='ctrl-raw'):
    # Exact records from the task: ticks [0,1,2,8], humidities [0,3,5,5].
    return {'id': trace_id, 'job': 'label-control', 'subject': subject,
            'gauge': 'bench-h', 'cartridge_digest': shift_digest,
            'frames': [
                {'tick': 0, 'humidity': 0, 'optical': 0},
                {'tick': 1, 'humidity': 3, 'optical': 3},
                {'tick': 2, 'humidity': 5, 'optical': 5},
                {'tick': 8, 'humidity': 5, 'optical': 5}]}


def backfill_frames():
    return [{'tick': 4, 'humidity': 5, 'optical': 5},
            {'tick': 6, 'humidity': 5, 'optical': 5}]


class TestCacheBackfill(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'station.sqlite3'
        self.desk = Workbench(self.path)
        self.desk.register(source('lot'))
        self.desk.call('sweep', 'pellicle', payload=source('loop'))
        self.shift = self.desk.call('open', 'pellicle', None, {
            'id': 'ctrl-shift', 'sweep': 'loop', 'cartridge': 'cart-ctrl',
            'direction': 'rising', 'operator': 'station-operator'})
        self.desk.call('record', 'pellicle', 'ctrl-shift',
                       broken_trace(self.shift['digest']))

    def dispatch_raw(self, desk=None, ticket='ctrl-ticket-raw'):
        desk = desk or self.desk
        return desk.call('dispatch', 'pellicle', 'ctrl-shift',
                         {'id': ticket, 'office': 'lab', 'trace': 'ctrl-raw'})

    def test_broken_evidence_is_refused_but_record_is_retained(self):
        with self.assertRaisesRegex(ValueError, 'stable coverage'):
            self.dispatch_raw()
        inventory = self.desk.call('inventory', 'pellicle')
        self.assertEqual(inventory['record_ids']['parcel'], [])
        self.assertEqual(inventory['record_ids']['trace'], ['ctrl-raw'])
        # The dry view already shows the missing chain.
        view = self.desk.call('supplements', 'pellicle', 'ctrl-raw')
        self.assertFalse(view['ticket_qualification']['passed'])
        self.assertEqual(view['ticket_qualification']['stable']['duration'], 0)
        # Travel itself was always qualified.
        self.assertTrue(view['ticket_qualification']['motion']['passed'])

    def test_cold_restart_backfill_makes_the_original_run_issuable(self):
        with self.assertRaises(ValueError):
            self.dispatch_raw()

        # Process restart: a fresh Workbench over the same SQLite journal.
        reopened = Workbench(self.path)
        supplement = reopened.call('supplement', 'pellicle', 'ctrl-raw',
                                   {'id': 'cache-4-6', 'frames': backfill_frames()})
        self.assertEqual(supplement['trace'], 'ctrl-raw')
        self.assertEqual(supplement['shift'], 'ctrl-shift')
        self.assertEqual(supplement['subject'], 'control-spec-A')
        self.assertEqual(supplement['job'], 'label-control')
        self.assertEqual(supplement['gauge'], 'bench-h')
        self.assertEqual(supplement['cartridge_digest'], self.shift['digest'])

        view = reopened.call('supplements', 'pellicle', 'ctrl-raw')
        self.assertEqual([f['tick'] for f in view['merged_frames']], [0, 1, 2, 4, 6, 8])
        self.assertTrue(view['ticket_qualification']['passed'])
        self.assertEqual(view['ticket_qualification']['stable']['covered_interval'], [2, 8])

        ticket = reopened.call('dispatch', 'pellicle', 'ctrl-shift',
                               {'id': 'ctrl-ticket', 'office': 'lab', 'trace': 'ctrl-raw'})
        self.assertEqual([row['id'] for row in ticket['evidence_records']],
                         ['ctrl-raw', 'cache-4-6'])
        self.assertEqual(ticket['stable']['covered_interval'], [2, 8])
        self.assertEqual(ticket['motion']['last_direction'], 'rising')
        self.assertEqual(ticket['motion']['last_distance'], 5)

        ack = reopened.call('verify', 'pellicle', 'ctrl-ticket',
                             {'office': 'lab', 'digest': ticket['digest'],
                              'inspector': 'receiving-lab'})
        self.assertEqual(ack['observed'], 5)
        csv_report = reopened.call('deliveries.csv', 'pellicle')
        self.assertIn('ctrl-ticket', csv_report)
        self.assertIn(',lab,label-control,control-spec-A,5,5,1,', csv_report)
        custody = reopened.call('custody', 'pellicle')
        lab_row = next(row for row in custody if row['office'] == 'lab')
        self.assertEqual((lab_row['issued'], lab_row['accepted']), (1, 1))
        label = reopened.call('label.txt', 'pellicle', 'ctrl-ticket')
        self.assertIn('Evidence records trace:ctrl-raw, supplement:cache-4-6', label)
        self.assertIn('ticks 2..8 (6 beats', label)

        # Another cold restart reads back trace, supplement and signed ticket.
        third = Workbench(self.path)
        self.assertEqual(third.call('trace', 'pellicle', 'ctrl-raw')['id'], 'ctrl-raw')
        self.assertEqual([s['id'] for s in
                          third.call('supplements', 'pellicle', 'ctrl-raw')['supplements']],
                         ['cache-4-6'])
        reread = third.call('ticket', 'pellicle', 'ctrl-ticket')
        self.assertEqual(reread['digest'], ticket['digest'])
        self.assertEqual(third.call('checklist', 'pellicle', 'ctrl-ticket')['inspector'],
                         'receiving-lab')

    def test_supplement_cannot_replace_readings_or_leave_original_span(self):
        base = {'id': 'bad', 'frames': backfill_frames()}
        with self.assertRaisesRegex(ValueError, 'same tick'):
            self.desk.call('supplement', 'pellicle', 'ctrl-raw',
                           {**base, 'id': 'collision',
                            'frames': [{'tick': 2, 'humidity': 5, 'optical': 5},
                                       {'tick': 4, 'humidity': 5, 'optical': 5}]})
        with self.assertRaisesRegex(ValueError, 'first and last tick'):
            self.desk.call('supplement', 'pellicle', 'ctrl-raw',
                           {'id': 'out-of-span',
                            'frames': [{'tick': 9, 'humidity': 5, 'optical': 5},
                                       {'tick': 10, 'humidity': 5, 'optical': 5}]})
        with self.assertRaisesRegex(ValueError, 'must reference the path original trace'):
            self.desk.call('supplement', 'pellicle', 'ctrl-raw',
                           {'id': 'wrong-ref', 'trace': 'other-trace',
                            'frames': backfill_frames()})
        # Nothing illegal was sealed.
        self.assertEqual(self.desk.call('inventory', 'pellicle')['record_ids']['supplement'],
                         [])

    def test_another_round_with_same_ticks_cannot_supplement_original(self):
        # A brand-new run measuring the same tick/humidity values is a separate
        # trace; it must not rescue the original broken trajectory.
        other = broken_trace(self.shift['digest'], subject='control-spec-C',
                             trace_id='ctrl-other-round')
        self.desk.call('record', 'pellicle', 'ctrl-shift', other)
        with self.assertRaisesRegex(ValueError, 'stable coverage'):
            self.dispatch_raw()
        with self.assertRaisesRegex(ValueError, 'stable coverage'):
            self.desk.call('dispatch', 'pellicle', 'ctrl-shift',
                           {'id': 'other-ticket', 'office': 'lab',
                            'trace': 'ctrl-other-round'})
        # Only a supplement explicitly linked to ctrl-raw repairs it.
        self.desk.call('supplement', 'pellicle', 'ctrl-raw',
                       {'id': 'cache-4-6', 'frames': backfill_frames()})
        ticket = self.dispatch_raw(ticket='ctrl-ticket')
        self.assertEqual(ticket['trace'], 'ctrl-raw')
        self.assertEqual(ticket['specimen'], 'control-spec-A')

    def test_duplicate_supplement_id_is_a_conflict(self):
        body = {'id': 'cache-4-6', 'frames': backfill_frames()}
        self.desk.call('supplement', 'pellicle', 'ctrl-raw', body)
        # Same record identity with different interior frames still hits the
        # journal primary key rather than overwriting the sealed supplement.
        with self.assertRaises(Conflict):
            self.desk.call('supplement', 'pellicle', 'ctrl-raw', {
                'id': 'cache-4-6',
                'frames': [{'tick': 3, 'humidity': 5, 'optical': 5},
                           {'tick': 5, 'humidity': 5, 'optical': 5}]})
        self.assertEqual(
            [s['id'] for s in
             self.desk.call('supplements', 'pellicle', 'ctrl-raw')['supplements']],
            ['cache-4-6'])


if __name__ == '__main__':
    unittest.main()
