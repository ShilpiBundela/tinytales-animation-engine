import unittest
from scene_validation import validate_scene

class SceneTests(unittest.TestCase):
    def setUp(self):
        self.scene = {"background":"assets/demo.png","duration":2}
    def test_defaults(self):
        validate_scene(self.scene)
    def test_invalid_dimensions(self):
        for width in (0, 1279, True, 1280.0):
            with self.subTest(width=width), self.assertRaises(ValueError):
                validate_scene(dict(self.scene,width=width))
    def test_invalid_duration(self):
        for duration in (None, -1, float("nan")):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                validate_scene(dict(self.scene,duration=duration))
    def test_layer(self):
        layer = {"image":"assets/sprite.png","x":0.2,"y":0.8,"height":0.2,"end_x":0.8}
        validate_scene(dict(self.scene,layers=[layer]))
        with self.assertRaises(ValueError):
            validate_scene(dict(self.scene,layers=[dict(layer,end_x=2)]))
