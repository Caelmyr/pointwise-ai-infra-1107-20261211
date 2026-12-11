from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fiberbath.desk.service import Workbench
from fiberbath.wire.routes import dispatch
from fixtures import source


class TestTaskHttpRoutes(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.desk = Workbench(Path(folder.name) / 'wire.sqlite3')
        self.assertEqual(dispatch(self.desk, 'POST', '/lots', source('lot')).status, 201)
        self.assertEqual(dispatch(self.desk, 'POST', '/lots/pellicle/sweep',
                                  source('loop')).status, 201)
        self.assertEqual(dispatch(self.desk, 'POST', '/lots/pellicle/sweep',
                                  source('calm')).status, 201)

    def post(self, path, body):
        return dispatch(self.desk, 'POST', path, body)

    def get(self, path):
        return dispatch(self.desk, 'GET', path)

    def test_loop_report_and_direct_open_over_http(self):
        reply = self.get('/lots/pellicle/loop/loop')
        self.assertEqual(reply.status, 200)
        self.assertEqual(reply.body['mean'], [4, 1])
        self.assertTrue(reply.body['eligible'])

        rejected = self.post('/lots/pellicle/open', {
            'id': 'calm-shift', 'sweep': 'calm', 'cartridge': 'c',
            'direction': 'rising', 'operator': 'op'})
        self.assertEqual(rejected.status, 400)
        self.assertIn('cannot open a direction shift', rejected.body['error'])

        opened = self.post('/lots/pellicle/open', {
            'id': 'ctrl-shift', 'sweep': 'loop', 'cartridge': 'cart-ctrl',
            'direction': 'rising', 'operator': 'station-op'})
        self.assertEqual(opened.status, 201, opened.body)
        digest = opened.body['digest']
        self.assertEqual(len(digest), 64)
        sweep_entry = dispatch(self.desk, 'POST', '/lots/pellicle/journal-entry',
                              {'collection': 'sweep', 'key': 'loop'})
        self.assertEqual(opened.body['opening']['sweep_fingerprint'],
                         sweep_entry.body['fingerprint'])

        # Wrong method on a write-only shelf action.
        self.assertEqual(self.get('/lots/pellicle/open').status, 405)

        trace = {'id': 'ctrl-raw', 'job': 'label-control', 'subject': 'http-spec',
                 'gauge': 'bench-h', 'cartridge_digest': digest,
                 'frames': [{'tick': t, 'humidity': h, 'optical': 5}
                            for t, h in ((0, 0), (1, 3), (2, 5), (8, 5))]}
        recorded = self.post('/lots/pellicle/record/ctrl-shift', trace)
        self.assertEqual(recorded.status, 201, recorded.body)

        refused = self.post('/lots/pellicle/dispatch/ctrl-shift',
                            {'id': 'ticket-raw', 'office': 'lab', 'trace': 'ctrl-raw'})
        self.assertEqual(refused.status, 400)
        self.assertIn('stable coverage', refused.body['error'])

        supplement = self.post('/lots/pellicle/supplement/ctrl-raw',
                               {'id': 'cache-4-6', 'frames': [
                                   {'tick': 4, 'humidity': 5, 'optical': 5},
                                   {'tick': 6, 'humidity': 5, 'optical': 5}]})
        self.assertEqual(supplement.status, 201, supplement.body)

        view = self.get('/lots/pellicle/supplements/ctrl-raw')
        self.assertEqual(view.status, 200)
        self.assertTrue(view.body['ticket_qualification']['passed'])

        ticket = self.post('/lots/pellicle/dispatch/ctrl-shift',
                           {'id': 'ticket-ok', 'office': 'lab', 'trace': 'ctrl-raw'})
        self.assertEqual(ticket.status, 201, ticket.body)
        self.assertEqual([r['id'] for r in ticket.body['evidence_records']],
                         ['ctrl-raw', 'cache-4-6'])

        ack = self.post('/lots/pellicle/verify/ticket-ok',
                        {'office': 'lab', 'digest': ticket.body['digest'],
                         'inspector': 'receiving'})
        self.assertEqual(ack.status, 201, ack.body)

        board = self.get('/lots/pellicle/board/ctrl-shift')
        self.assertEqual(board.status, 200)
        control = next(j for j in board.body['jobs'] if j['job'] == 'label-control')
        self.assertEqual(control['status'], 'accepted')

        label = self.get('/lots/pellicle/label.txt/ticket-ok')
        self.assertEqual(label.status, 200)
        self.assertEqual(label.mime, 'text/plain; charset=utf-8')
        self.assertIn('supplement:cache-4-6', label.body)

        # Unknown record still maps to 404.
        self.assertEqual(self.get('/lots/pellicle/loop/ghost').status, 404)


if __name__ == '__main__':
    unittest.main()
