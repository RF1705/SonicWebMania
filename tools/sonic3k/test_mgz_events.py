"""Asset-free tests for explicit MGZ research events."""
import json
from pathlib import Path
import tempfile
import unittest
from mgz_events import Events, Region
from mgz_quake import Quake


class EventTests(unittest.TestCase):
    def test_once_and_reset(self):
        e=Events([Region('a',10,20,30,40,4,2)])
        q=Quake()
        self.assertIsNone(e.tick(9,20,0,q))
        self.assertEqual(e.tick(10,20,1,q),'a')
        self.assertEqual(q.offset(1),2)
        self.assertIsNone(e.tick(20,30,5,q))
        e.reset()
        self.assertEqual(e.tick(20,30,6,q),'a')

    def test_overlap_and_expiry(self):
        e=Events([Region('a',0,0,10,10,2),Region('b',0,0,10,10,3)])
        q=Quake()
        self.assertEqual(e.tick(0,0,0,q),'a')
        self.assertIsNone(e.tick(0,0,1,q))
        self.assertEqual(e.tick(0,0,2,q),'b')
        self.assertIsNone(e.tick(0,0,5,q))

    def test_bounds_and_validation(self):
        r=Region('a',0,0,1,1)
        self.assertFalse(r.contains(1,0))
        self.assertFalse(r.contains(0,1))
        with self.assertRaises(ValueError): Events([r,r])
        with self.assertRaises(ValueError): Region('x',1,0,0,1)
        with self.assertRaises(ValueError): Region('x',0,0,1,1,0)

    def test_local_act_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'events.json'
            p.write_text(json.dumps({'2':[dict(name='a',left=0,top=0,right=1,bottom=1)]}))
            self.assertEqual(len(Events.load(p,'1').regions),0)
            self.assertEqual(len(Events.load(p,'2').regions),1)


if __name__ == '__main__':
    unittest.main()
