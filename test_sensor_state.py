import unittest
from unittest.mock import patch

from examples.instruments import offset
from sensor_state import Readings, display_motion, extension


class SensorTest(unittest.TestCase):
    def test_stationary_rotated_missing(self):
        sample = [10, 0, 0, 9.81, None, None, None]
        for angle in range(4):
            self.assertEqual(display_motion(sample, angle), sample)
        self.assertEqual(display_motion([9, 1, 2, 3, 4, 5, 6], 1), [9,-2,1,3,4,-6,5])
        self.assertEqual(display_motion([9, 1, 2, 3, 4, 5, 6], 3), [9,2,-1,3,4,6,-5])
        self.assertEqual(extension(b'["orientation",9,[2,3,null]]'), ("orientation", [2,3,None]))
        self.assertEqual(extension(b'["proximity",7,4]'), ("proximity", [7,4]))
        for body in (b'["light",0,NaN]', b'["orientation",100,[4,0,0]]', b'["light",-1,3]',
                     b'["other",5,null]', b'["proximity",1,true]', b'["motion",3,{}]'):
            with self.assertRaises(ValueError):
                extension(body)

    @patch("sensor_state.time.monotonic")
    def test_rate_expiry_redaction_and_revoke(self, clock):
        clock.return_value = 7
        readings = Readings()
        readings.put("location", [51.321, 4.56, 1250])
        readings.put("battery", [96, True])
        for i in range(13):
            self.assertEqual(readings.put("light", [i, 20]), i < 12)
        self.assertEqual(readings.last["location"][1], 1250)
        self.assertNotIn("51.321", str(readings.labels()))
        for i in range(51):
            clock.return_value = 7 + i / 50
            readings.put("motion", [i * 20, 0,0,9.81,None,None,None])
        self.assertEqual(readings.hz, 50)
        clock.return_value = 30
        self.assertIn("Light · stale", readings.labels())
        self.assertIn("Motion · stale", readings.labels())
        self.assertIn("Battery 96% · charging", readings.labels())
        readings.revoke("location")
        self.assertFalse(readings.put("location", [1,2,3]))
        readings.clear()
        self.assertFalse(readings.labels())

    def test_relative_consumers(self):
        self.assertIsNone(offset("motion", [1,None,None,None], [0,0,0,9.81]))
        self.assertEqual(offset("motion", [1,0,0,9.81], [0,0,0,9.81]), (0,0))
        self.assertAlmostEqual(offset("motion", [1,1,0,1], [0,0,0,9.81])[0], 45)
        self.assertAlmostEqual(offset("location", [0,-179.99,50], [0,179.99,50])[0], 2223.9)
