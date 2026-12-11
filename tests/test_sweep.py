import unittest

from fiberbath.sweep.service import (branch_export, compare, cycle_inventory, cycle_sheet, instrument_register,
                                    missing_intervals, overview, preset_index, read)
from fixtures import rack, source


class TestSweep(unittest.TestCase):
    def test_independent_row_order_is_canonical(self):
        work=rack()
        original=source('loop')
        reversed_rows={**original,'readings':original['readings'][::-1]}
        self.assertEqual(read(original,work),read(reversed_rows,work))
        self.assertEqual(overview(work,read(reversed_rows,work)),overview(work,read(original,work)))

    def test_pooled_mark_report_retains_identical_sweep_marginals(self):
        work=rack()
        left=read(source('calm'),work)
        right=read(source('loop'),work)
        self.assertTrue(compare(work,left,right)['same_marginals'])
        self.assertEqual(overview(work,right)['marks'][0]['histogram'],[[-2,2],[2,2]])
        self.assertNotEqual(cycle_sheet(work,left)['cycles'],cycle_sheet(work,right)['cycles'])

    def test_competing_cycle_cannot_fill_a_missing_branch_mark(self):
        work=rack()
        no_mark=source('loop')
        no_mark['readings'].pop(0)
        batch=read(no_mark,work)
        result=cycle_inventory(work,batch)
        self.assertEqual(result['complete_cycles'],1)
        self.assertEqual(result['cycles'][0]['missing']['rising'],[0])
        details=missing_intervals(work,batch)['coverage']
        self.assertIn({'cycle':'cycle-a','direction':'rising','holes':[{'ends':[0,0],'marks':1}]},details)

    def test_zero_observations_are_an_empty_histogram(self):
        raw=source('calm')
        raw['readings'].clear()
        work=rack()
        empty=read(raw,work)
        marks=overview(work,empty)['marks']
        self.assertTrue(all(x['histogram']==[] and x['minimum'] is None for x in marks))
        self.assertEqual(instrument_register(work,empty)['marks'][0]['samples'],0)

    def test_duplicate_position_in_one_branch_cannot_add_evidence(self):
        raw=source('calm')
        raw['readings'].append(raw['readings'][0])
        with self.assertRaisesRegex(ValueError,'repeat observation'):
            read(raw,rack())

    def test_other_gauge_cannot_complete_survey(self):
        raw=source('loop')
        raw['gauge']='different'
        with self.assertRaisesRegex(ValueError,'different reference or gauge'):
            read(raw,rack())

    def test_explicit_mark_and_branch_filters_are_distinct(self):
        work=rack()
        evidence=read(source('loop'),work)
        collected=preset_index(work,evidence,{'marks':[6,0]})['marks']
        self.assertEqual([row['point'] for row in collected],[6,0])
        self.assertEqual(len(collected[0]['observations']),4)
        filtered=branch_export(work,evidence,{'direction':'falling','cycle':'cycle-b'})
        self.assertEqual(filtered['summary']['histogram'],[[-2,4]])
