"""Asset-free regression for the Marble Garden earthquake preview."""
import unittest
from mgz_quake import Quake


class QuakeTests(unittest.TestCase):
    def test_idle_and_reset(self):
        q = Quake()
        self.assertEqual(q.offset(0), 0)
        q.trigger(10)
        self.assertTrue(q.active(10))
        q.reset()
        self.assertFalse(q.active(10))
        self.assertEqual(q.offset(10), 0)

    def test_envelope_and_expiry(self):
        q = Quake()
        q.trigger(100, 8, 4)
        self.assertEqual([q.offset(i) for i in range(99, 109)],
                         [0, 4, 4, -3, -3, 2, 2, -1, -1, 0])
        self.assertFalse(q.active(108))

    def test_invalid_parameters(self):
        q = Quake()
        for duration, amplitude in ((0, 4), (601, 4), (60, 0), (60, 17)):
            with self.assertRaises(ValueError):
                q.trigger(0, duration, amplitude)

    def test_retrigger(self):
        q = Quake()
        q.trigger(0, 60, 2)
        q.trigger(10, 4, 8)
        self.assertEqual(q.offset(10), 8)
        self.assertEqual(q.offset(14), 0)


if __name__ == '__main__':
    unittest.main()
