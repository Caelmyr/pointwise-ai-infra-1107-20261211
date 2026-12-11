from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fiberbath.desk.service import Workbench
from fiberbath.journal.contracts import Conflict
from fixtures import card, installation, source


class DirectionShiftCase(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'desk.sqlite3'
        self.desk = Workbench(self.path)
        self.desk.register(source('lot'))
        for name in ('calm', 'loop', 'weighted'):
            self.desk.call('sweep', 'pellicle', payload=source(name))

    def call(self, action, key=None, body=None):
        return self.desk.call(action, 'pellicle', key, body)

    def open_loop(self, direction='rising', shift_id='rise-class', cartridge='cart-1'):
        return self.call('open', None, {
            'id': shift_id, 'sweep': 'loop', 'cartridge': cartridge,
            'direction': direction, 'operator': 'duty-officer'})

    def test_loop_report_is_readable_from_the_workbench(self):
        report = self.call('loop', 'loop')
        self.assertEqual(report['mean'], [4, 1])
        self.assertTrue(report['eligible'])

    def test_direct_open_binds_sweep_original_fingerprint_and_cartridge_digest(self):
        shift = self.open_loop()
        sweep_record = self.call('journal-entry', None,
                                 {'collection': 'sweep', 'key': 'loop'})
        self.assertEqual(shift['opening']['sweep_fingerprint'],
                         sweep_record['fingerprint'])
        self.assertEqual(shift['opening']['report']['cycles'][0]['loop_difference'], [4, 1])
        self.assertEqual(len(shift['digest']), 64)
        # The stored shift reads back identically after reopening.
        reopened = Workbench(self.path)
        self.assertEqual(reopened.call('shift', 'pellicle', 'rise-class'), shift)

    def test_calm_and_weighted_cannot_open_and_do_not_take_the_slot(self):
        for sweep_name in ('calm', 'weighted'):
            with self.subTest(sweep=sweep_name):
                with self.assertRaisesRegex(ValueError, 'cannot open a direction shift'):
                    self.call('open', None, {
                        'id': f'{sweep_name}-shift', 'sweep': sweep_name,
                        'cartridge': 'cart-x', 'direction': 'rising',
                        'operator': 'duty-officer'})
        self.assertEqual(self.call('inventory')['record_ids']['shift'], [])
        # The qualified loop can still open afterwards.
        self.assertTrue(self.open_loop()['digest'])
        self.assertEqual(self.call('inventory')['record_ids']['shift'], ['rise-class'])

    def test_direct_open_and_manual_certificate_install_share_one_chamber_slot(self):
        shift = self.open_loop()
        self.call('certificate', None, card())
        with self.assertRaises(Conflict):
            self.call('install', None, installation())
        self.assertEqual(self.call('shift', 'rise-class')['digest'], shift['digest'])

    def run_rising_main_shift(self):
        shift = self.open_loop()
        self.call('record', 'rise-class', {
            'id': 'damp-run', 'job': 'label-damp', 'subject': 'damp-spec',
            'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
            'frames': [{'tick': t, 'humidity': h, 'optical': 100 + h}
                       for t, h in ((0, 0), (2, 2), (4, 4), (6, 6), (8, 8),
                                    (10, 8), (12, 8))]})
        self.call('record', 'rise-class', {
            'id': 'control-run', 'job': 'label-control', 'subject': 'control-spec',
            'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
            'frames': [{'tick': t, 'humidity': h, 'optical': 200 + h}
                       for t, h in ((0, 0), (1, 3), (2, 5), (4, 5), (6, 5), (8, 5))]})
        damp = self.call('dispatch', 'rise-class',
                         {'id': 'ticket-damp', 'office': 'damp-desk', 'trace': 'damp-run'})
        control = self.call('dispatch', 'rise-class',
                            {'id': 'ticket-control', 'office': 'lab', 'trace': 'control-run'})
        self.call('verify', 'ticket-damp',
                  {'office': 'damp-desk', 'digest': damp['digest'], 'inspector': 'damp-ok'})
        self.call('verify', 'ticket-control',
                  {'office': 'lab', 'digest': control['digest'], 'inspector': 'lab-ok'})
        return shift, damp, control

    def test_rising_strategy_delivers_damp_and_control_while_dry_waits(self):
        shift, damp, control = self.run_rising_main_shift()
        board = self.call('board', 'rise-class')
        jobs = {row['job']: row for row in board['jobs']}
        self.assertEqual(jobs['label-damp']['status'], 'accepted')
        self.assertEqual(jobs['label-damp']['accepted'], ['ticket-damp'])
        self.assertEqual(jobs['label-control']['status'], 'accepted')
        self.assertEqual(jobs['label-control']['accepted'], ['ticket-control'])
        dry = jobs['label-dry']
        self.assertEqual(dry['status'], 'waiting_other_shift')
        self.assertEqual(dry['reason']['code'], 'base_distance_below_runup')
        self.assertEqual(dry['reason']['distance'], 2)
        self.assertEqual(dry['reason']['alternative_direction'], 'falling')
        self.assertEqual(dry['reason']['alternative_window'], [0, 7])
        self.assertEqual(self.call('office-status', None,
                                    {'office': 'dry-desk', 'shift': 'rise-class'})
                         ['specimens'], [])
        label = self.call('label.txt', 'ticket-control')
        self.assertIn('Last directed leg rising 5 grid units', label)
        self.assertIn('Terminal stable humidity at 5: ticks 2..8 (6 beats', label)
        self.assertIn('Evidence records trace:control-run', label)
        self.assertIn(shift['digest'], label)
        self.assertEqual(damp['stable']['covered_interval'], [8, 12])
        self.assertEqual(damp['motion']['last_distance'], 8)

    def test_falling_strategy_flips_which_end_label_waits(self):
        shift = self.open_loop(direction='falling', shift_id='fall-class', cartridge='cart-2')
        self.call('record', 'fall-class', {
            'id': 'dry-run', 'job': 'label-dry', 'subject': 'dry-spec',
            'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
            'frames': [{'tick': t, 'humidity': h, 'optical': 300 + h}
                       for t, h in ((0, 10), (2, 8), (4, 6), (6, 4), (8, 2),
                                    (10, 2), (12, 2))]})
        self.call('record', 'fall-class', {
            'id': 'control-down', 'job': 'label-control', 'subject': 'control-down-spec',
            'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
            'frames': [{'tick': t, 'humidity': h, 'optical': 400 + h}
                       for t, h in ((0, 10), (1, 8), (2, 6), (4, 5), (6, 5), (8, 5))]})
        dry = self.call('dispatch', 'fall-class',
                        {'id': 'ticket-dry', 'office': 'dry-desk', 'trace': 'dry-run'})
        control = self.call('dispatch', 'fall-class',
                            {'id': 'ticket-control-down', 'office': 'lab',
                             'trace': 'control-down'})
        self.call('verify', 'ticket-dry',
                  {'office': 'dry-desk', 'digest': dry['digest'], 'inspector': 'dry-ok'})
        self.call('verify', 'ticket-control-down',
                  {'office': 'lab', 'digest': control['digest'], 'inspector': 'lab-ok'})
        board = self.call('board', 'fall-class')
        jobs = {row['job']: row for row in board['jobs']}
        self.assertEqual(jobs['label-dry']['status'], 'accepted')
        self.assertEqual(jobs['label-control']['status'], 'accepted')
        damp = jobs['label-damp']
        self.assertEqual(damp['status'], 'waiting_other_shift')
        self.assertEqual(damp['reason']['distance'], 2)
        self.assertEqual(damp['reason']['alternative_direction'], 'rising')
        self.assertEqual(damp['reason']['alternative_window'], [3, 10])
        self.assertEqual(dry['motion']['last_direction'], 'falling')
        self.assertEqual(dry['motion']['last_distance'], 8)


if __name__ == '__main__':
    unittest.main()
