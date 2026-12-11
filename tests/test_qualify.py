import unittest

from fiberbath.chamber.qualify import (directed_legs, merge_frames, motion_verdict,
                                       stable_verdict, ticket_qualification)
from fixtures import mounted, rack


def frames(pairs):
    return [{'tick': tick, 'humidity': humidity, 'optical': 10}
            for tick, humidity in pairs]


class TestMotionLeg(unittest.TestCase):
    def test_specified_control_record_travel_is_qualified(self):
        # The exact independent-station raw record: ticks [0,1,2,8],
        # humidities [0,3,5,5].
        trace_frames = frames([(0, 0), (1, 3), (2, 5), (8, 5)])
        verdict = motion_verdict(mounted('rising'), trace_frames)
        self.assertTrue(verdict['passed'], verdict['reason'])
        self.assertEqual(verdict['last_direction'], 'rising')
        self.assertEqual(verdict['last_distance'], 5)
        self.assertEqual(verdict['last_leg']['start_tick'], 0)
        self.assertEqual(verdict['last_leg']['end_tick'], 2)

    def test_flat_hold_does_not_reset_the_leg(self):
        legs = directed_legs(frames([(0, 0), (1, 3), (2, 5), (3, 5), (4, 5)]))
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]['distance'], 5)

    def test_reversal_resets_direction_and_distance(self):
        # Up to the goal, back one unit, then one more up: the final leg is
        # only one grid unit and cannot satisfy a 3-unit rising run-up.
        trajectory = frames([(0, 0), (1, 3), (2, 5), (3, 4), (4, 5)])
        verdict = motion_verdict(mounted('rising'), trajectory)
        self.assertFalse(verdict['passed'])
        self.assertEqual(verdict['last_direction'], 'rising')
        self.assertEqual(verdict['last_distance'], 1)

        # The same reset rule applies on a falling cartridge: the final
        # 6 -> 5 transition opens a fresh falling leg of only one unit.
        down = frames([(0, 10), (1, 7), (2, 5), (3, 6), (4, 5)])
        verdict_down = motion_verdict(mounted('falling'), down)
        self.assertFalse(verdict_down['passed'])
        self.assertEqual(verdict_down['last_direction'], 'falling')
        self.assertEqual(verdict_down['last_distance'], 1)

    def test_short_final_approach_fails_runup(self):
        # Goal 2 from the dry base 0: the whole rising run is only 2 units.
        verdict = motion_verdict(mounted('rising'), frames([(0, 0), (1, 1), (2, 2)]))
        self.assertFalse(verdict['passed'])
        self.assertEqual(verdict['last_distance'], 2)

    def test_no_directional_move_fails(self):
        verdict = motion_verdict(mounted('rising'), frames([(0, 5), (1, 5)]))
        self.assertFalse(verdict['passed'])
        self.assertIsNone(verdict['last_direction'])


class TestStableHold(unittest.TestCase):
    def test_broken_sample_gap_has_no_terminal_coverage(self):
        verdict = stable_verdict(5, frames([(0, 0), (1, 3), (2, 5), (8, 5)]))
        self.assertFalse(verdict['passed'])
        self.assertEqual(verdict['covered_interval'], [8, 8])
        self.assertEqual(verdict['duration'], 0)
        self.assertEqual(verdict['edges'], [])

    def test_backfilled_frames_chain_six_beats_to_last_frame(self):
        merged = frames([(0, 0), (1, 3), (2, 5), (4, 5), (6, 5), (8, 5)])
        verdict = stable_verdict(5, merged)
        self.assertTrue(verdict['passed'], verdict['reason'])
        self.assertEqual(verdict['covered_interval'], [2, 8])
        self.assertEqual(verdict['duration'], 6)
        self.assertEqual(verdict['edges'], [[2, 4], [4, 6], [6, 8]])

    def test_exactly_four_covered_beats_passes_inclusively(self):
        # Target samples at ticks 4, 6, 8 chain exactly four covered beats.
        boundary = stable_verdict(5, frames([(0, 0), (1, 3), (4, 5), (6, 5), (8, 5)]))
        self.assertEqual(boundary['covered_interval'], [4, 8])
        self.assertEqual(boundary['duration'], 4)
        self.assertTrue(boundary['passed'])

    def test_pair_gap_over_two_beats_breaks_chain(self):
        verdict = stable_verdict(5, frames([(0, 0), (2, 5), (5, 5), (7, 5)]))
        # nearest edge (5,7) gap2 is fine; edge (2,5) gap3 breaks, so the
        # evidenced suffix is [5,7] = 2 beats < 4.
        self.assertEqual(verdict['covered_interval'], [5, 7])
        self.assertFalse(verdict['passed'])

    def test_terminal_frame_off_goal_fails(self):
        verdict = stable_verdict(5, frames([(0, 0), (2, 5), (4, 5), (6, 4)]))
        self.assertFalse(verdict['passed'])


class TestMergedQualification(unittest.TestCase):
    def test_merged_original_and_supplements_are_tick_sorted(self):
        original = {'frames': frames([(0, 0), (1, 3), (2, 5), (8, 5)])}
        supplements = [{'frames': frames([(6, 5), (4, 5)])}]
        merged = merge_frames(original, supplements)
        self.assertEqual([f['tick'] for f in merged], [0, 1, 2, 4, 6, 8])

    def test_duplicate_tick_in_merge_is_refused(self):
        original = {'frames': frames([(0, 0), (2, 5)])}
        with self.assertRaisesRegex(ValueError, 'one tick'):
            merge_frames(original, [{'frames': frames([(2, 5)])}])

    def test_combined_verdict_reports_both_gates(self):
        work = rack()
        shift = mounted('rising')
        trace = {'job': 'label-control', 'frames': frames([(0, 0), (1, 3), (2, 5), (8, 5)])}
        broken = ticket_qualification(work, shift, trace)
        self.assertFalse(broken['passed'])
        self.assertTrue(broken['motion']['passed'])
        self.assertFalse(broken['stable']['passed'])
        self.assertEqual(len(broken['reasons']), 1)

        supplements = [{'frames': frames([(4, 5), (6, 5)])}]
        healed = ticket_qualification(work, shift, trace, supplements=supplements)
        self.assertTrue(healed['passed'], healed['reasons'])


if __name__ == '__main__':
    unittest.main()
