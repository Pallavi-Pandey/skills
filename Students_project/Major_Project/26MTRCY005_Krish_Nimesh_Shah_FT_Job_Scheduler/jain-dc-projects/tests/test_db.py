import tempfile, unittest, time
from pathlib import Path
from ftrjs.db import Store

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Store(Path(self.tmp.name)/'test.sqlite3')
    def tearDown(self): self.tmp.cleanup()
    def test_leader_epoch_fences_old_leader(self):
        ok,e1=self.db.leadership('a',0.01); self.assertTrue(ok)
        time.sleep(0.02)
        ok,e2=self.db.leadership('b',10); self.assertTrue(ok); self.assertGreater(e2,e1)
        self.assertFalse(self.db.leadership('a',10)[0])
    def test_idempotent_commit(self):
        leader,epoch=self.db.leadership('a',10); self.assertTrue(leader)
        self.db.create_job(1,3,'j1')
        job=self.db.claim_job('w1',epoch,10); self.assertIsNotNone(job)
        self.assertEqual(self.db.complete('j1','w1',epoch,6),(True,'COMMITTED'))
        self.assertEqual(self.db.complete('j1','w1',epoch,6),(True,'DUPLICATE_IGNORED'))
        self.assertEqual(self.db.snapshot()['jobs'][0]['state'],'COMPLETED')
    def test_expired_job_lease_can_be_reclaimed(self):
        _,epoch=self.db.leadership('a',10); self.db.create_job(1,10,'j2')
        job=self.db.claim_job('w1',epoch,0.01); self.assertIsNotNone(job)
        time.sleep(0.02)
        job2=self.db.claim_job('w2',epoch,10); self.assertIsNotNone(job2)
        self.assertEqual(job2['job_id'],'j2')
    def test_stale_epoch_cannot_commit(self):
        _,e1=self.db.leadership('a',0.01); self.db.create_job(1,2,'j3')
        self.db.claim_job('w1',e1,10); time.sleep(0.02); _,e2=self.db.leadership('b',10)
        self.assertNotEqual(e1,e2)
        self.assertEqual(self.db.complete('j3','w1',e1,3),(False,'STALE_EPOCH'))

if __name__=='__main__': unittest.main()
