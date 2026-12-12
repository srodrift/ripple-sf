import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
import pricing_state as ps

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.old=ps.DB;ps.DB=str(Path(self.temp.name)/"test.db")
        self.run="pricing-v2-test";ps.seed(self.run,{"fare":285,"wage":1961,"cash":300000})
    def tearDown(self):ps.DB=self.old;self.temp.cleanup()
    def week(self,n):
        for c in ps.CUSTOMERS:
            ps.commit(self.run,n,c.id,"purchase",{"units":c.baseline_units,"action":"fixture","_meta":{"mode":"test-fixture"}})
        for actor in ps.EMPLOYEES:
            ps.commit(self.run,n,actor,"budget",{"trip_cut":0,"savings_cut":0,"request_assistance":False,"_meta":{"mode":"test-fixture"}})
        return ps.commit(self.run,n,"fogline","settlement",{"action":"settle"})[0]
    def test_replay_and_six_weeks(self):
        for n in range(1,7):
            self.week(n)
            if n<6:ps.commit(self.run,n,"fogline","strategy",{"strategy":{"action":"maintain"}})
        e=ps.evidence(self.run)
        self.assertEqual(e["document"]["stage"],"complete")
        self.assertEqual(len(e["document"]["weeks"]),6)
        self.assertEqual(e["document"]["economy"]["cash"],720000)
        self.assertTrue(e["reconciliation"]["ok"])
        self.assertEqual(e["reconciliation"]["ledger_entries"],47)
    def test_duplicate_purchase_and_settlement(self):
        first,dup=ps.commit(self.run,1,"daniel","purchase",{"units":6})
        again,dup=ps.commit(self.run,1,"daniel","purchase",{"units":0})
        self.assertTrue(dup);self.assertEqual(first,again)
        row=self.week(1);before=ps.get_run(self.run)
        _,dup=ps.commit(self.run,1,"fogline","settlement",{})
        self.assertTrue(dup);self.assertEqual(before,ps.get_run(self.run));self.assertEqual(row["effects"]["settlement"]["margin"],70000)
    def test_invalid_transaction_atomic(self):
        before=ps.get_run(self.run)
        with self.assertRaises(ValueError):ps.commit(self.run,1,"daniel","purchase",{"units":999})
        self.assertEqual(before,ps.get_run(self.run))
        self.assertIsNone(ps.existing(self.run,1,"daniel","purchase"))
    def test_process_exit_after_price_commit(self):
        self.week(1)
        # A real local child-process exit, not an authenticated Diagrid experiment.
        env=dict(os.environ,RIPPLE_PRICING_DB=ps.DB)
        code="import pricing_state as s,os;s.commit('pricing-v2-test',1,'fogline','strategy',{'strategy':{'action':'increase','price_pct':5}});os._exit(71)"
        r=subprocess.run([sys.executable,"-c",code],env=env,check=False)
        self.assertEqual(r.returncode,71)
        old=ps.get_run(self.run);self.assertEqual(old["document"]["economy"]["price"],525)
        t,dup=ps.commit(self.run,1,"fogline","strategy",{"strategy":{"action":"increase","price_pct":5}})
        self.assertTrue(dup);self.assertEqual(ps.get_run(self.run),old)
        self.assertEqual((t["effects"]["price_before"],t["effects"]["price_after"]),(500,525))
        self.assertTrue(ps.evidence(self.run)["reconciliation"]["ok"])
    def test_seed_conflict_and_stale(self):
        with self.assertRaises(ValueError):ps.seed(self.run,{"fare":500})
        ps.commit(self.run,1,"daniel","purchase",{"units":6},0)
        with self.assertRaises(RuntimeError):ps.commit(self.run,1,"priya","purchase",{"units":9},0)
    def test_unfunded_budget(self):
        run=self.run;self.week(1)
        ps.commit(run,1,"fogline","strategy",{"strategy":{"action":"reduce_hours","employee":"maya","hours_cut":5}})
        with self.assertRaises(ValueError):ps.commit(run,2,"maya","budget",{"trip_cut":0,"savings_cut":0,"request_assistance":False})
        t,_=ps.commit(run,2,"maya","budget",{"trip_cut":0,"savings_cut":0,"request_assistance":True})
        self.assertTrue(t["effects"]["budget"]["needs_assistance"])
if __name__=="__main__":unittest.main()
