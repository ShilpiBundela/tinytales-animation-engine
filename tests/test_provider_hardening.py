import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from providers import DurableBudget,BudgetExceeded
from asset_lock import asset_lock

class HardeningTests(unittest.TestCase):
    def test_durable_budget(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"budget.db"
            a=DurableBudget(path,100)
            a.reserve(70)
            b=DurableBudget(path,100)
            self.assertEqual(b.used,70)
            with self.assertRaises(BudgetExceeded):
                b.reserve(31)
            b.refund(20)
            self.assertEqual(a.used,50)
            with self.assertRaises(ValueError):
                DurableBudget(path,101)
    def test_cache_lock_serializes(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"asset"
            def work(i):
                with asset_lock(path,2):
                    if path.exists():
                        return False
                    path.write_text(str(i))
                    return True
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(work,range(8))),1)
