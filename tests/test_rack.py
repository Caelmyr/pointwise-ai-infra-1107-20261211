import unittest

from fiberbath.rack.service import (anchor_check, coupon_totals, engineering_ranges, grid_map, lot_card,
                                   read, requester_sheet, select_jobs, use_register)
from fixtures import rack, source


class TestRack(unittest.TestCase):
    def test_nonuniform_grid_keeps_real_intervals(self):
        result=grid_map(rack())
        self.assertEqual(result['total_width'],6)
        self.assertEqual([row['width'] for row in result['intervals']],[1,3,2])
        self.assertEqual(result['span'],[0,10])

    def test_equal_or_reverse_calibration_marks_are_rejected(self):
        raw=source('lot')
        for marks in ([0,1,1,6],[0,4,1,6]):
            with self.subTest(marks=marks), self.assertRaisesRegex(ValueError,'strictly increasing'):
                read({**raw,'grid':marks})

    def test_unknown_extent_and_boolean_tick_do_not_become_number(self):
        raw=source('lot')
        for value in (True,-1,11):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError,'goal'):
                changed=[{**raw['uses'][0],'goal':value},*raw['uses'][1:]]
                read({**raw,'uses':changed})

    def test_same_humidity_can_have_independent_jobs(self):
        raw=source('lot')
        raw['uses'][0]['goal']=raw['uses'][1]['goal']
        raw['uses'][0]['office']='lab'
        parsed=read(raw)
        sheet=requester_sheet(parsed,{'office':'lab'})
        self.assertEqual(sheet['target_register'],[{'humidity':5,'job_ids':['label-control','label-dry']}])
        self.assertEqual(len(use_register(parsed)['uses']),3)

    def test_mutating_use_identity_is_rejected(self):
        raw=source('lot')
        raw['uses'][1]['id']=raw['uses'][0]['id']
        with self.assertRaisesRegex(ValueError,'distinct'):
            read(raw)
        with self.assertRaisesRegex(ValueError,'once'):
            select_jobs(rack(),{'uses':['label-dry','label-dry']})

    def test_stage_window_matches_inclusive_endpoint(self):
        rows=engineering_ranges(rack(),{'from':2,'to':5,'office':'dry-desk'})['orders']
        self.assertEqual([row['id'] for row in rows],['label-dry'])
        self.assertEqual(lot_card(rack())['by_medium']['alpha-web']['maximum'],8)

    def test_check_grid_tracks_gaps_and_repeated_observations(self):
        found=anchor_check(rack(),{'points':[0,4,4,8]})
        self.assertEqual(found['missing'],[1,6])
        self.assertEqual(found['off_grid'],[8])
        self.assertEqual(found['duplicate_marks'],1)
        self.assertEqual(len(coupon_totals(rack())['offices']),3)
