"""Asset-free water geometry, native synchronization and oxygen regression."""
import struct
import unittest
from unittest.mock import patch
from export_aiz import md5
from water import WaterState


def row(slot,x,y,kind,width=0,pool_height=0,**extra):
    values={md5('filter'):b'\xff',md5('type'):bytes([kind]),
            md5('size'):struct.pack('<ii',width*65536,pool_height*65536)}
    values.update({md5(k):v for k,v in extra.items()})
    return slot,x*65536,y*65536,values


class Native:
    def __init__(self):
        self.state=(100,100,False);self.water=False;self.calls=[]
    def set_underwater(self,value):
        self.water=value;self.calls.append(value)


class Game:
    lives=3
    pending=0
    def die(self):
        if not self.pending:self.lives-=1;self.pending=4


class WaterTests(unittest.TestCase):
    def make(self,rows):
        with patch('water.load_sprites',return_value=None):
            return WaterState(None,rows,dry_level=1024)

    def test_pool_and_crossing(self):
        w=self.make([row(1,100,200,1,80,100)]);n=Native();g=Game()
        w.observe_native(n,g);self.assertEqual(n.calls,[])
        n.state=(100,180,False);w.observe_native(n,g)
        self.assertEqual(n.calls,[True]);self.assertEqual(w.air,1800)
        for _ in range(120):w.observe_native(n,g)
        self.assertEqual(w.air,1680);self.assertEqual(n.calls,[True])
        n.state=(141,180,False);w.observe_native(n,g)
        self.assertEqual(n.calls,[True,False]);self.assertEqual(w.air,1800)

    def test_drowning_and_wet_respawn(self):
        w=self.make([row(1,0,150,0)]);n=Native();g=Game()
        n.state=(100,180,False);w.observe_native(n,g)
        for _ in range(w.AIR):w.observe_native(n,g)
        self.assertEqual((g.lives,g.pending,w.air),(2,4,0))
        w.observe_native(n,g);self.assertEqual(g.lives,2)
        # Native respawn itself clears the water flag.
        n.water=False;g.pending=0;w.reset();w.observe_native(n,g)
        self.assertTrue(n.water);self.assertEqual(w.air,1800)
        self.assertEqual(n.calls,[True,True])

    def test_height_trigger_and_filter(self):
        trigger=row(2,100,100,3,100,100,height=struct.pack('<ii',140*65536,60*65536),speed=b'\x08',buttonTag=b'\x00',destroyOnTrigger=b'\x00')
        w=self.make([row(1,0,200,0),trigger]);n=Native();g=Game()
        n.state=(110,116,False)
        for _ in range(35):w.observe_native(n,g)
        self.assertEqual(w.level,60);self.assertEqual(n.calls,[True])

    def test_source_bubble_replenishes_air(self):
        import math
        w=self.make([row(1,0,50,0),row(2,100,300,2)])
        n=Native();g=Game();n.state=(190,318,False)
        for _ in range(245):w.observe_native(n,g)
        large=[b for b in w.bubbles if b[3] and b[2]>=60]
        self.assertEqual(len(large),1)
        bx,by,age,_=large[0]
        n.state=(bx+4*math.sin((age+1)/12),by-w.BUBBLE_SPEED+18,False)
        w.observe_native(n,g)
        self.assertEqual(w.air,1800);self.assertFalse(any(b[3] for b in w.bubbles))

    def test_unsupported_schema(self):
        with self.assertRaises(ValueError):self.make([row(1,0,0,9)])


if __name__=='__main__':unittest.main()
