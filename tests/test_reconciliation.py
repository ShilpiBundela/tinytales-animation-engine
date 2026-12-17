import tempfile
import unittest
from pathlib import Path
from providers import DurableBudget,BudgetExceeded
from scene_validation import validate_scene

class ReconcileTests(unittest.TestCase):
    def test_reconcile_once_and_overage(self):
        with tempfile.TemporaryDirectory() as d:
            b=DurableBudget(Path(d)/"b.db",100)
            charge=b.begin_charge("test",80)
            b.complete_charge(charge,80)
            b.reconcile(charge,110,"invoice-line-1")
            b.reconcile(charge,110,"invoice-line-1")
            self.assertEqual(b.used,110)
            with self.assertRaises(BudgetExceeded):
                b.begin_charge("test",1)
    def test_video_scene(self):
        validate_scene({"video":"output/clip.mp4","duration":5})
        with self.assertRaises(ValueError):
            validate_scene({"video":"output/clip.mp4","background":"a.png","duration":5})
