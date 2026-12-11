from fractions import Fraction
import unittest

from fiberbath.permit.service import (attachment, cartridge_card, certificate_summary, inspection_round,
                                     install, mounted_mark, paired_envelopes, permit_register, targets)
from fiberbath.sweep.service import read
from fixtures import card, installation, mounted, rack, source


class TestPermit(unittest.TestCase):
    def test_external_ratio_keeps_exact_reduced_sign(self):
        doc={**card(),'difference':[-6,8]}
        parsed=attachment(doc,read(source('loop'),rack()))
        self.assertEqual(parsed.difference,Fraction(-3,4))
        self.assertEqual(parsed.wire()['difference'],[-3,4])

    def test_up_and_down_different_base_and_windows(self):
        rising,falling=mounted(),mounted('falling')
        self.assertEqual(rising['seed'],0)
        self.assertEqual(falling['seed'],10)
        self.assertEqual(cartridge_card(rack(),rising)['rated_window'],[3,10])
        self.assertEqual(cartridge_card(rack(),falling)['rated_window'],[0,7])
        self.assertNotEqual(rising['digest'],falling['digest'])

    def test_editor_and_reader_cannot_be_same_person(self):
        raw=installation()
        raw['operator']=card()['reader']
        with self.assertRaisesRegex(ValueError,'independent'):
            install(rack(),card(),raw)
        raw={**installation(),'certificate':'other'}
        with self.assertRaisesRegex(ValueError,'different certificate'):
            install(rack(),card(),raw)

    def test_reading_sha_covers_direction_and_physical_limits(self):
        original=mounted()
        self.assertTrue(mounted_mark(original)['confirmed'])
        self.assertFalse(mounted_mark({**original,'runup':1})['confirmed'])
        self.assertFalse(mounted_mark({**original,'direction':'falling'})['confirmed'])

    def test_planning_reports_why_current_job_does_not_fit(self):
        summary=inspection_round(rack(),mounted(),{'uses':['label-dry','label-control']})
        self.assertEqual([row['status'] for row in summary['planned']],
                         ['insufficient-base-distance','within-window'])
        self.assertEqual(summary['planned'][0]['remaining'],1)
        self.assertFalse(targets(mounted(),{'humidity':[2,5]})['fits'])
        self.assertTrue(targets(mounted(),{'humidity':[3,5,10]})['fits'])

    def test_maintenance_alternative_is_separate_from_installed_direction(self):
        result=paired_envelopes(rack(),mounted())
        self.assertEqual(result['only_on_mounted_cartridge'],['label-damp'])
        self.assertEqual(result['only_after_cartridge_replacement'],['label-dry'])
        self.assertEqual(result['both_after_equilibration'],['label-control'])

    def test_certificate_inventory_only_binds_own_installed_device(self):
        entry=mounted()
        result=permit_register(card(),[entry,{**entry,'evidence':'other'}])
        self.assertEqual([item['digest'] for item in result['cartridges']],[entry['digest']])
        pretty=certificate_summary(card(),{'registered_cycles':3,'complete_cycles':2})
        self.assertEqual(pretty['manifest_counts'],{'registered':3,'complete':2})
