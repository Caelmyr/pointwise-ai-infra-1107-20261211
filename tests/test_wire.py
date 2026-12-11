from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from fiberbath.desk.service import Workbench
from fiberbath.wire.client import Station, station_check
from fiberbath.wire.contracts import MAX_BODY
from fiberbath.wire.http import document, listening, payload_from
from fiberbath.wire.routes import dispatch, endpoints
from fixtures import source


class TestWire(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.desk=Workbench(Path(folder.name)/'desk.sqlite3')

    def test_http_ready_requires_journal_and_routes_match_relay(self):
        with listening(self.desk,'127.0.0.1',0) as server:
            worker=Thread(target=lambda:server.serve_forever(poll_interval=0.015))
            worker.start()
            try:
                local=Station(f'http://127.0.0.1:{server.server_port}')
                self.assertEqual(station_check(local)['health']['registered_lots'],0)
                response=local.relay('POST','/lots',source('lot'))
                self.assertEqual(response['status'],201)
                self.assertEqual(station_check(local)['health']['registered_lots'],1)
                failure=local.relay('GET','/lots/pellicle/ticket/ghost',None)
                self.assertEqual(failure['status'],404)
            finally:
                server.shutdown()
                worker.join(timeout=1)

    def test_body_reading_has_a_hard_limit_and_validates_declared_size(self):
        size=payload_from(BytesIO(b'{}'),str(MAX_BODY+1))
        self.assertEqual(size.status,413)
        with self.assertRaisesRegex(ValueError,'declared size'):
            payload_from(BytesIO(b'{}'),'3')

    def test_duplicate_json_key_and_non_finite_readings_fail(self):
        for payload in (b'{"tick":1,"tick":2}',b'{"optical":NaN}'):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError,'invalid JSON'):
                document(payload)

    def test_unknown_routes_differ_from_known_wrong_methods(self):
        self.assertEqual(dispatch(self.desk,'GET','/lots/pellicle/missing').status,404)
        self.assertEqual(dispatch(self.desk,'GET','/lots/pellicle/install').status,405)
        self.assertEqual(dispatch(self.desk,'GET','/lots?x=1').status,400)
        self.assertIn('POST /lots/<lot>/dispatch/<key>',endpoints())

    def test_station_cli_keeps_requests_local(self):
        for url in ('http://192.0.2.1:8090','https://127.0.0.1:40','http://u:p@127.0.0.1:40'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                Station(url).origin()
        with self.assertRaisesRegex(ValueError,'endpoint path'):
            Station('http://127.0.0.1:5').relay('GET','//outside.invalid',None)

    def test_csv_is_a_real_non_json_response(self):
        self.desk.register(source('lot'))
        report=dispatch(self.desk,'GET','/lots/pellicle/deliveries.csv')
        self.assertEqual(report.mime,'text/csv; charset=utf-8')
        self.assertIn('optical,ack,digest',report.body)

    def test_new_duplicate_lot_maps_to_conflict(self):
        first=dispatch(self.desk,'POST','/lots',source('lot'))
        second=dispatch(self.desk,'POST','/lots',source('lot'))
        self.assertEqual((first.status,second.status),(201,409))
        self.assertEqual(dispatch(self.desk,'GET','/lots').body,{'lots':['pellicle']})
