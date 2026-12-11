import unittest

from fiberbath.sweep.loopgap import loop_report
from fiberbath.sweep.service import read as read_sweep
from fixtures import rack, source


def report_for(name, work=None):
    work = work or rack()
    return loop_report(work, read_sweep(source(name), work))


def sweep_raw(cycles, grid=(0, 1, 4, 6), gauge='bench-h', reference='fibre-proof',
              sweep_id='synthetic'):
    """Build a sweep document from cycle -> direction -> mark -> residual."""
    readings = []
    for cycle, branches in cycles.items():
        for direction, marks in branches.items():
            for point, residual in marks.items():
                readings.append({'cycle': cycle, 'direction': direction, 'point': point,
                                 'optical': 12 + residual, 'estimate': 12})
    return {'id': sweep_id, 'reference': reference, 'gauge': gauge, 'readings': readings}


class TestLoopGapExamples(unittest.TestCase):
    def test_calm_has_zero_loop_gap_every_cycle_and_cannot_open(self):
        report = report_for('calm')
        self.assertEqual(report['total_width'], 6)
        self.assertEqual([c['loop_difference'] for c in report['cycles']],
                         [[0, 1], [0, 1]])
        self.assertEqual([c['area'] for c in report['cycles']], [[0, 1], [0, 1]])
        self.assertEqual(report['mean'], [0, 1])
        self.assertEqual(report['complete_cycles'], 2)
        self.assertFalse(report['same_nonzero_sign'])
        self.assertFalse(report['eligible'])
        self.assertIsNone(report['authorized_direction'])

    def test_loop_has_reduced_exact_four_and_qualifies_rising(self):
        report = report_for('loop')
        for cycle in report['cycles']:
            self.assertEqual(cycle['area'], [24, 1])
            self.assertEqual(cycle['loop_difference'], [4, 1])
            self.assertEqual(cycle['sign'], 1)
            self.assertEqual(cycle['missing'], {'rising': [], 'falling': []})
        self.assertEqual(report['mean'], [4, 1])
        self.assertEqual(report['mean_abs'], [4, 1])
        self.assertTrue(report['same_nonzero_sign'])
        self.assertTrue(report['eligible'])
        self.assertEqual(report['authorized_direction'], 'rising')

    def test_weighted_nonuniform_grid_uses_real_interval_widths(self):
        report = report_for('weighted')
        # widths 1, 3, 2 -> trapezoid area 5 + 3 + 6 = 14; 14/6 reduces to 7/3
        for cycle in report['cycles']:
            self.assertEqual(cycle['area'], [14, 1])
            self.assertEqual(cycle['loop_difference'], [7, 3])
        self.assertEqual(report['mean'], [7, 3])
        self.assertTrue(report['same_nonzero_sign'])
        # 7/3 < 3 so the weighted replay verifies geometry but not installation.
        self.assertFalse(report['eligible'])
        self.assertEqual(report['authorized_direction'], 'rising')

    def test_report_is_stable_under_reading_reorder(self):
        original = source('loop')
        shuffled = {**original, 'readings': original['readings'][::-1]}
        work = rack()
        self.assertEqual(loop_report(work, read_sweep(original, work)),
                         loop_report(work, read_sweep(shuffled, work)))

    def test_common_same_mark_offset_cancels_between_branches(self):
        work = rack()
        base = loop_report(work, read_sweep(source('loop'), work))
        shifted = source('loop')
        for row in shifted['readings']:
            # A common offset applied to BOTH branches at the same grid mark.
            row['optical'] += 5 + row['point']
        moved = loop_report(work, read_sweep(shifted, work))
        self.assertEqual(moved['cycles'], base['cycles'])
        self.assertEqual(moved['mean'], base['mean'])


class TestLoopGapStatistics(unittest.TestCase):
    def test_incomplete_cycle_is_excluded_without_filling(self):
        work = rack()
        cycles = {
            'keep-a': {'rising': {0: 2, 1: 2, 4: 2, 6: 2},
                       'falling': {0: -2, 1: -2, 4: -2, 6: -2}},
            'keep-b': {'rising': {0: 2, 1: 2, 4: 2, 6: 2},
                       'falling': {0: -2, 1: -2, 4: -2, 6: -2}},
            'broken': {'rising': {0: 99, 1: 99, 4: 99},
                       'falling': {0: -99, 1: -99, 4: -99, 6: -99}},
        }
        report = loop_report(work, read_sweep(sweep_raw(cycles), work))
        self.assertEqual(report['registered_cycles'], 3)
        self.assertEqual(report['complete_cycles'], 2)
        broken = next(c for c in report['cycles'] if c['cycle'] == 'broken')
        self.assertFalse(broken['complete'])
        self.assertEqual(broken['missing']['rising'], [6])
        self.assertIsNone(broken['loop_difference'])
        self.assertEqual(report['mean'], [4, 1])
        self.assertTrue(report['eligible'])

    def test_cycles_are_weighted_equally_by_exact_mean(self):
        work = rack()
        # Constant branch gap g gives loop difference g (residual diff is
        # constant across marks); choose g=4 and g=5 for the two cycles.
        cycles = {
            'a': {'rising': {x: 4 for x in work.grid},
                  'falling': {x: 0 for x in work.grid}},
            'b': {'rising': {x: 5 for x in work.grid},
                  'falling': {x: 0 for x in work.grid}},
        }
        report = loop_report(work, read_sweep(sweep_raw(cycles), work))
        self.assertEqual([c['loop_difference'] for c in report['cycles']],
                         [[4, 1], [5, 1]])
        self.assertEqual(report['mean'], [9, 2])  # (4 + 5) / 2

    def test_single_complete_cycle_cannot_open(self):
        work = rack()
        cycles = {'only': {'rising': {x: 10 for x in work.grid},
                           'falling': {x: 0 for x in work.grid}}}
        report = loop_report(work, read_sweep(sweep_raw(cycles), work))
        self.assertEqual(report['complete_cycles'], 1)
        self.assertFalse(report['eligible'])

    def test_mixed_signs_block_opening_even_with_large_mean_abs(self):
        work = rack()
        cycles = {
            'up': {'rising': {x: 8 for x in work.grid},
                   'falling': {x: 0 for x in work.grid}},
            'down': {'rising': {x: 0 for x in work.grid},
                     'falling': {x: 8 for x in work.grid}},
        }
        report = loop_report(work, read_sweep(sweep_raw(cycles), work))
        self.assertEqual(report['mean'], [0, 1])
        self.assertFalse(report['same_nonzero_sign'])
        self.assertFalse(report['eligible'])

    def test_mean_threshold_is_inclusive_at_exactly_three(self):
        work = rack()
        cycles = {name: {'rising': {x: 3 for x in work.grid},
                         'falling': {x: 0 for x in work.grid}}
                  for name in ('a', 'b')}
        report = loop_report(work, read_sweep(sweep_raw(cycles), work))
        self.assertEqual(report['mean'], [3, 1])
        self.assertTrue(report['eligible'])
        # The weighted geometry gives 7/3 < 3 and must stay refused.
        raw = sweep_raw({
            'a': {'rising': {0: 8, 1: -2, 4: 0, 6: 2},
                  'falling': {0: -2, 1: -2, 4: -2, 6: -2}},
            'b': {'rising': {0: 8, 1: -2, 4: 0, 6: 2},
                  'falling': {0: -2, 1: -2, 4: -2, 6: -2}}})
        below = loop_report(work, read_sweep(raw, work))
        self.assertEqual(below['mean'], [7, 3])
        self.assertFalse(below['eligible'])


if __name__ == '__main__':
    unittest.main()
