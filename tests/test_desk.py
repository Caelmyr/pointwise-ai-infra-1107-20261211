from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fiberbath.desk.service import Workbench
from fiberbath.journal.contracts import Conflict, Unknown
from fixtures import card, excursion, installation, source


class TestDesk(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'desk.sqlite3'
        self.desk=Workbench(self.path)
        self.desk.register(source('lot'))
        self.desk.call('sweep','pellicle',payload=source('loop'))
        self.desk.call('certificate','pellicle',payload=card())

    def call(self,action,key=None,body=None):
        return self.desk.call(action,'pellicle',key,body)

    def deliver(self):
        active=self.call('install',body=installation())
        trace=self.call('record','shift',excursion(active))
        return self.call('dispatch','shift',{'id':'ticket','office':'lab','trace':trace['id']})

    def test_ordinary_chain_read_back_released_material(self):
        ticket=self.deliver()
        reopened=Workbench(self.path)
        self.assertEqual(reopened.call('ticket','pellicle','ticket'),ticket)
        self.assertEqual(ticket['label']['target'],5)
        self.assertEqual(self.call('source-audit')[0]['terminal_matches'],True)

    def test_shutdown_and_reissue_cannot_reconsume_physical_piece(self):
        ticket=self.deliver()
        with self.assertRaises(Conflict):
            self.call('dispatch','shift',{'id':'new','office':'lab','trace':ticket['trace']})
        with self.assertRaises(Unknown):
            self.call('ticket','new')
        self.assertEqual(ticket,self.call('ticket','ticket'))

    def test_cartridge_frozen_for_same_lot(self):
        initial=self.call('install',body=installation())
        with self.assertRaises(Conflict):
            self.call('install',body={**installation('falling'),'id':'next'})
        self.assertEqual(self.call('shift','shift'),initial)

    def test_valid_ack_retrievable_without_new_dispatch(self):
        ticket=self.deliver()
        raw={'office':'lab','digest':ticket['digest'],'inspector':'receiving'}
        self.call('verify','ticket',raw)
        with self.assertRaises(Conflict):
            self.call('verify','ticket',raw)
        self.assertFalse(self.call('checklist','ticket')['ready_to_confirm'])
        self.assertEqual(self.call('checklist','ticket')['inspector'],'receiving')

    def test_dry_run_motion_leaves_no_record(self):
        initial=self.call('install',body=installation())
        revision=self.call('inventory')['generation']
        report=self.call('motion','shift',excursion(initial,[0,6,5]))
        self.assertEqual(report['decrement'],1)
        self.assertEqual(self.call('inventory')['generation'],revision)
        with self.assertRaises(Unknown):
            self.call('trace','log')

    def test_bad_device_endpoint_does_not_produce_parcel(self):
        active=self.call('install',body=installation())
        trace=self.call('record','shift',excursion(active,[0,2,4]))
        with self.assertRaisesRegex(ValueError,'did not reach'):
            self.call('dispatch','shift',{'id':'wrong','office':'lab','trace':trace['id']})
        self.assertEqual(self.call('inventory')['record_ids']['parcel'],[])

    def test_full_source_search_is_read_only(self):
        overview=self.call('certificate-card','paper')
        self.assertEqual(overview['manifest_counts']['complete'],2)
        history=self.call('history',body={'after':0,'limit':2})
        self.assertEqual([row['collection'] for row in history['rows']],['rack','sweep'])
        self.assertEqual(self.call('inventory')['generation'],3)


    def test_floor_status_reconciles_only_actual_issues(self):
        ticket=self.deliver()
        view=self.call('floor-status','shift')
        active=next(row for row in view['jobs'] if row['id']=='label-control')
        self.assertEqual(active,{'id':'label-control','measurements':1,'issued':['ticket'],'accepted':[]})
        self.call('verify','ticket',{'office':'lab','digest':ticket['digest'],'inspector':'receiving'})
        accepted=next(row for row in self.call('floor-status','shift')['jobs'] if row['id']=='label-control')
        self.assertEqual(accepted['accepted'],['ticket'])
        self.assertEqual(self.call('receipt-range','shift')['out_of_range'],
                         [{'job':'label-dry','requested':2,'nearest':3}])
        shift=self.call('shift','shift')
        inspected=self.call('gauge-match',ticket['trace'],{'gauge':'bench-h','cartridge_digest':shift['digest']})
        self.assertEqual(inspected['ending_optical'],ticket['label']['optical'])
