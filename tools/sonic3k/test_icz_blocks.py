"""Asset-free ice block bounds, synchronization and restoration."""
import unittest
from icz_blocks import IceBlock,IceBlocks


class Native:
    def __init__(self):self.ice_block_ages=[]
    def configure_ice_blocks(self,rows):
        self.rows=list(rows);self.ice_block_ages=[-1]*len(self.rows)


class BlockTests(unittest.TestCase):
    def test_native_state_and_render_mask(self):
        n=Native();b=IceBlocks([IceBlock(4,5,2,2,3),IceBlock(8,5,1,1,4)])
        b.configure(n)
        self.assertEqual(n.rows,[(4,5,2,2,3),(8,5,1,1,4)])
        self.assertEqual(b.transform(123,4,5),123)
        n.ice_block_ages=[0,-1];b.observe(n)
        for c,r in ((4,5),(5,5),(4,6),(5,6)):
            self.assertEqual(b.transform(123,c,r),65535)
        self.assertEqual(b.transform(123,8,5),123)
        n.ice_block_ages=[45,-1];b.observe(n)
        self.assertEqual(b.transform(123,4,5),65535)
        n.ice_block_ages=[-1,-1];b.observe(n)
        self.assertEqual(b.transform(123,4,5),123)

    def test_invalid_or_overlapping_regions(self):
        for args in ((0,0,0,1,1),(0,0,1,1,0),(0,0,1,1,8),(-1,0,1,1,1)):
            with self.assertRaises(ValueError):IceBlock(*args)
        with self.assertRaises(ValueError):IceBlocks([IceBlock(4,5,2,2),IceBlock(5,6,1,1)])

    def test_invalid_native_state(self):
        with self.assertRaises(ValueError):IceBlocks([IceBlock(0,0,1,1)]).observe(Native())


if __name__=='__main__':unittest.main()
