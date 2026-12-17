import unittest
from motion import pose, blinking

class MotionTests(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(pose({}, 0.7), (0, 1, 0))
    def test_bounce(self):
        self.assertAlmostEqual(pose({"bounce":0.1,"period":2},1)[0],-0.1)
    def test_breathing_rotation(self):
        _, scale, angle = pose({"breathing":0.05,"rotation":10,"period":2},0.5)
        self.assertAlmostEqual(scale,1.05)
        self.assertAlmostEqual(angle,10)
    def test_blink(self):
        self.assertFalse(blinking({},0))
        self.assertTrue(blinking({},3.9))
        self.assertFalse(blinking({},4))
