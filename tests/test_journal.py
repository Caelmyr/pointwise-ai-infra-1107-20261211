from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from fiberbath.journal.contracts import Conflict, Corrupt, Unknown
from fiberbath.journal.service import Ledger, association, inventory, kind_sizes, stored_record, verify_generation


class TestJournal(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'test.sqlite3'
        self.ledger=Ledger(self.path)
        with self.ledger.session(write=True) as stored:
            stored.seal('L','rack',{'id':'L','gauge':'D'})

    def write(self,identity='a',customer=None):
        with self.ledger.session(write=True) as held:
            held.seal('L','parcel',{'id':identity,'used':True},customer)

    def test_reopen_reads_same_seal_and_generation(self):
        self.write()
        with Ledger(self.path).session() as ledger:
            parcel=ledger.find('L','parcel','a')
            self.assertEqual(parcel,{'id':'a','used':True})
            self.assertEqual(inventory(ledger,'L')['generation'],2)
            self.assertEqual(ledger.known_lots(),['L'])

    def test_rollback_does_not_skip_generation_or_leave_parcel(self):
        with self.assertRaisesRegex(RuntimeError,'test interlock'):
            with self.ledger.session(write=True) as journal:
                journal.seal('L','parcel',{'id':'aborted'})
                raise RuntimeError('test interlock')
        self.write()
        with self.ledger.session() as journal:
            self.assertEqual(journal.revision('L'),2)
            with self.assertRaises(Unknown):
                journal.find('L','parcel','aborted')

    def test_simultaneous_claims_for_specimen_only_commit_one_book_entry(self):
        barrier=Barrier(2)
        def post(name):
            barrier.wait(timeout=1)
            try:
                self.write(name,'material-01')
            except Conflict:
                return 'held'
            return 'issued'
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(post,['p','q'])),['issued','held'])
        with self.ledger.session() as journal:
            self.assertEqual(journal.revision('L'),2)
            self.assertEqual(len(journal.list('L','parcel')),1)

    def test_modified_historical_payload_fails_checksum(self):
        self.write()
        database=self.ledger.open()
        try:
            database.execute('UPDATE lab_log SET payload=? WHERE id=?',('{"id":"a","used":false}','a'))
        finally:
            database.close()
        with self.ledger.session() as journal, self.assertRaisesRegex(Corrupt,'digest'):
            journal.find('L','parcel','a')

    def test_consistent_history_selects_record_and_checks_read_transaction(self):
        self.write()
        with self.ledger.session() as journal:
            detail=stored_record(journal,'L','parcel','a')
            self.assertEqual(detail['generation'],2)
            self.assertEqual(kind_sizes(journal,'L')['entries'][0]['stored'],1)
            self.assertTrue(verify_generation(journal,'L',2)['at_head'])
            joined=association(journal,'L',{'collection':'rack','key':'L'},{'collection':'parcel','key':'a'})
            self.assertEqual(joined['generation_delta'],1)
            self.assertFalse(joined['same_record'])

    def test_one_material_may_exist_in_distinct_lot_books(self):
        self.write(customer='fibre')
        with self.ledger.session(write=True) as journal:
            journal.seal('right','rack',{'id':'right'})
            journal.seal('right','parcel',{'id':'a'},'fibre')
        with self.ledger.session() as journal:
            self.assertEqual(journal.revision('L'),2)
            self.assertEqual(journal.revision('right'),2)

    def test_read_session_cannot_mint_signed_revisions(self):
        with self.ledger.session() as journal, self.assertRaisesRegex(ValueError,'writable'):
            journal.seal('L','parcel',{'id':'x'})
