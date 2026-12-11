import csv
import io
import unittest

from fiberbath.chamber.service import verify_endpoint
from fiberbath.parcel.service import (backup_label, checklist, countersign, custody, delivery_view,
                                     destination_load, handout, material_manifest, office_summary, packing,
                                     trace_receipts)
from fixtures import mounted, rack, witnessed


class TestParcel(unittest.TestCase):
    def setUp(self):
        self.rack=rack()
        self.shift=mounted()
        self.log=witnessed()
        self.answer=verify_endpoint(self.rack,self.shift,self.log)
        self.form={'id':'a','office':'lab','trace':self.log['id']}
        self.ticket=packing(self.rack,self.shift,self.log,self.answer,self.form)
        self.ack={'office':'lab','digest':self.ticket['digest'],'inspector':'receiver'}

    def test_receiving_office_is_bound_to_actual_job(self):
        with self.assertRaisesRegex(ValueError,'receiving office'):
            packing(self.rack,self.shift,self.log,self.answer,{**self.form,'office':'damp-desk'})
        self.assertEqual(self.ticket['specimen'],self.log['subject'])

    def test_permanent_reference_cannot_be_dispatched(self):
        proof={**self.log,'subject':self.rack.reference}
        with self.assertRaisesRegex(ValueError,'permanent reference'):
            packing(self.rack,self.shift,proof,self.answer,self.form)

    def test_confirmation_rejects_unrelated_content_or_party(self):
        for edit in ({'digest':'bad'},{'office':'damp-desk'}):
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError,'released strip'):
                countersign(self.ticket,{**self.ack,**edit})
        result=countersign(self.ticket,self.ack)
        self.assertEqual(result['observed'],85)
        self.assertEqual(checklist(self.ticket,result)['inspector'],'receiver')

    def test_csv_value_and_independent_label_match_measured_reading(self):
        result=countersign(self.ticket,self.ack)
        csv_rows=list(csv.DictReader(io.StringIO(handout([self.ticket],[result]))))
        self.assertEqual(csv_rows[0]['optical'],'85')
        self.assertEqual(csv_rows[0]['ack'],'1')
        self.assertIn(f"SHA-256 {self.ticket['digest']}", backup_label(self.ticket))
        self.assertEqual(custody([self.ticket],[result])[0]['extent'],[85,85])

    def test_paginated_outbound_reports_pending_ticket(self):
        other={**self.ticket,'id':'b','specimen':'wire-b'}
        page1=delivery_view([self.ticket,other],[],{'office':'lab','limit':1})
        page2=delivery_view([self.ticket,other],[],{'office':'lab','limit':1,'after':page1['cursor']})
        self.assertEqual(page1['cursor'],'a')
        self.assertEqual(page2['deliveries'][0]['ticket'],'b')
        self.assertFalse(page2['deliveries'][0]['ack'])
        self.assertIsNone(page2['cursor'])

    def test_material_and_despatch_summaries_keep_acceptance_separate(self):
        good=countersign(self.ticket,self.ack)
        self.assertEqual(office_summary([self.ticket],[good],{'office':'lab'})['accepted_by'],{'receiver':1})
        self.assertEqual(destination_load([self.ticket],[],{'accepted_only':True})['destination_load'],[])
        grouped=material_manifest([self.ticket],[],self.rack)['materials'][0]
        self.assertEqual(grouped['unconfirmed'],['a'])

    def test_source_attestation_compares_real_terminal_observations(self):
        matching=trace_receipts([self.ticket],[self.log])[0]
        self.assertTrue(matching['source_matched'] and matching['terminal_matches'])
        bad={**self.ticket,'label':{**self.ticket['label'],'optical':9}}
        altered=trace_receipts([bad],[self.log])[0]
        self.assertTrue(altered['source_matched'])
        self.assertFalse(altered['terminal_matches'])
