import tempfile
from pathlib import Path
import unittest
import pricing_state as ps
import pricing_view as pv

class ViewTests(unittest.TestCase):
    def test_read_only_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=ps.DB;ps.DB=str(Path(tmp)/"view.db")
            try:
                run="pricing-v2-view"
                self.assertFalse(pv.build(run)["exists"])
                ps.seed(run,{})
                first=pv.build(run,True,"RUNNING",[])
                self.assertEqual(len(first["citizens"]),6)
                self.assertEqual(first["metrics"]["periods_completed"],0)
                self.assertEqual(first["simulation_phase"],"running")
                row,_=ps.commit(run,1,"priya","purchase",{"units":0,"reasoning":"fixture"})
                offline=pv.build(run)
                self.assertEqual(offline["simulation_phase"],"interrupted")
                self.assertEqual(offline["ledger_count"],1)
                c=next(c for c in offline["citizens"] if c["id"]=="priya")
                self.assertEqual(c["cafe_spend"],0)
                self.assertEqual(c["decisions"][0]["txn_id"],row["txn_id"])
                self.assertEqual(offline["events"][1]["txn_id"],row["txn_id"])
                self.assertFalse(offline["graph_available"])
                self.assertEqual(ps.get_run(run)["revision"],1)
            finally:ps.DB=old
