from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fiberbath.desk.service import Workbench
from fixtures import source


class TestCompatibilityAliases(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.desk = Workbench(Path(folder.name) / 'alias.sqlite3')
        self.desk.register(source('lot'))
        self.desk.call('sweep', 'pellicle', payload=source('loop'))

    def test_alternative_names_reach_same_operations(self):
        self.assertEqual(self.desk.call('loop-gap', 'pellicle', 'loop')['mean'], [4, 1])
        self.assertEqual(self.desk.call('loop-report', 'pellicle', 'loop')['eligible'], True)

        shift = self.desk.call('open-shift', 'pellicle', None, {
            'id': 'alias-shift', 'sweep': 'loop', 'cartridge': 'alias-cart',
            'direction': 'rising', 'operator': 'alias-op'})
        self.assertTrue(shift['digest'])
        board = self.desk.call('shift-board', 'pellicle', 'alias-shift')
        self.assertEqual(board['shift'], 'alias-shift')

        trace = {'id': 'alias-raw', 'job': 'label-control', 'subject': 'alias-spec',
                 'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
                 'frames': [{'tick': 0, 'humidity': 0, 'optical': 1},
                            {'tick': 1, 'humidity': 3, 'optical': 3},
                            {'tick': 2, 'humidity': 5, 'optical': 5},
                            {'tick': 8, 'humidity': 5, 'optical': 5}]}
        self.desk.call('record', 'pellicle', 'alias-shift', trace)
        supplement = self.desk.call('backfill', 'pellicle', 'alias-raw', {
            'id': 'alias-cache', 'frames': [
                {'tick': 4, 'humidity': 5, 'optical': 5},
                {'tick': 6, 'humidity': 5, 'optical': 5}]})
        self.assertEqual(supplement['trace'], 'alias-raw')
        view = self.desk.call('cache', 'pellicle', 'alias-raw')
        self.assertTrue(view['ticket_qualification']['passed'])
        ticket = self.desk.call('dispatch', 'pellicle', 'alias-shift',
                                {'id': 'alias-ticket', 'office': 'lab', 'trace': 'alias-raw'})
        self.assertEqual(ticket['id'], 'alias-ticket')

    def test_cache_frames_alias_archives_supplement(self):
        shift = self.desk.call('open', 'pellicle', None, {
            'id': 'alias-shift-2', 'sweep': 'loop', 'cartridge': 'alias-cart-2',
            'direction': 'rising', 'operator': 'alias-op'})
        trace = {'id': 'alias-raw-2', 'job': 'label-control', 'subject': 'alias-spec-2',
                 'gauge': 'bench-h', 'cartridge_digest': shift['digest'],
                 'frames': [{'tick': 0, 'humidity': 0, 'optical': 1},
                            {'tick': 2, 'humidity': 5, 'optical': 5},
                            {'tick': 8, 'humidity': 5, 'optical': 5}]}
        self.desk.call('record', 'pellicle', 'alias-shift-2', trace)
        result = self.desk.call('cache-frames', 'pellicle', 'alias-raw-2', {
            'id': 'alias-cache-2', 'frames': [
                {'tick': 4, 'humidity': 5, 'optical': 5},
                {'tick': 6, 'humidity': 5, 'optical': 5}]})
        self.assertEqual(result['kind'], 'cache-supplement')


if __name__ == '__main__':
    unittest.main()
