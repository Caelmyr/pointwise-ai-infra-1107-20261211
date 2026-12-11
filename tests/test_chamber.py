import unittest

from fiberbath.chamber.service import (extrema, instrument_clock, mark_photos, motion_report, photo_series,
                                      record, trace_span, trace_time, verify_endpoint, witness_match)
from fixtures import excursion, mounted, rack, witnessed


class TestChamber(unittest.TestCase):
    def test_frame_clock_order_is_physical_order(self):
        raw=excursion()
        raw['frames'][1]['tick']=0
        with self.assertRaisesRegex(ValueError,'physical order'):
            record(rack(),mounted(),raw)

    def test_wrong_mount_digest_cannot_be_registered(self):
        raw=excursion()
        raw['cartridge_digest']='other-fingerprint'
        with self.assertRaisesRegex(ValueError,'different mounted'):
            record(rack(),mounted(),raw)

    def test_job_must_start_from_installed_base_bed(self):
        with self.assertRaisesRegex(ValueError,'cartridge base bed'):
            record(rack(),mounted(),excursion(marks=[1,3,5]))
        down=mounted('falling')
        accepted=record(rack(),down,excursion(down,[10,6,5]))
        self.assertEqual(accepted['frames'][0]['humidity'],10)

    def test_endpoint_reads_capture_actual_optical_value(self):
        shift=mounted()
        trace=witnessed([0,4,5])
        answer=verify_endpoint(rack(),shift,trace)
        self.assertEqual(answer['optical'],85)
        self.assertEqual(answer['tick'],4)
        with self.assertRaisesRegex(ValueError,'did not reach'):
            verify_endpoint(rack(),shift,witnessed([0,3,4]))

    def test_sensor_diagnostic_retains_rebound_and_holds(self):
        shift=mounted()
        data=excursion(shift,[0,3,6,5,5])
        result=motion_report(rack(),shift,data)
        self.assertEqual((result['increment'],result['decrement'],result['held']),(6,1,1))
        report=trace_span(record(rack(),shift,data))
        self.assertEqual(report['marks'],[0,6])
        self.assertEqual(report['endpoint'],5)

    def test_missing_time_window_yields_no_optical_mean(self):
        trace=witnessed([0,3,5])
        self.assertIsNone(photo_series(trace,{'start':1,'end':2})['optical_mean'])
        self.assertEqual(instrument_clock(trace,{'maximum_gap':1})['breaks'][0]['ticks'],[0,2])
        self.assertEqual(mark_photos(trace,{'low':3,'high':3})['observations'],[[2,3]])

    def test_external_observation_points_do_not_replace_trace(self):
        trace=witnessed([0,2,5,5])
        check=witness_match(trace,{'positions':[{'tick':2,'humidity':2},{'tick':3,'humidity':3}]})
        self.assertEqual(check['matched'],1)
        self.assertIsNone(check['comparisons'][1]['instrument'])
        self.assertEqual(extrema(trace)['bright_ticks'],[4,6])
        self.assertEqual(trace_time(trace)['trajectory'][-1]['reads'],2)
