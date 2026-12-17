import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_flingramps import placements

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,direction):
            return slot,100*65536,200*65536,{md5('filter'):b'\xff',md5('direction'):bytes([direction])}
        stage=SimpleNamespace(entities={'FlingRamp':[row(1,0),row(2,1),row(3,2)]})
        self.assertEqual([r.direction for r in placements(stage)],[0,1,2])
        stage.entities['FlingRamp'].append(row(4,3))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path)
    expected={'1':[(490,3744,960),(491,5664,1088),(492,12576,1216)],
              '2':[(644,3204,1660),(645,10016,1216)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536) for r in rows]==coords
        assert all(r.direction==1 for r in rows)
        print(f'MHZ{act}: {len(rows)} original FlingRamp triggers')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
