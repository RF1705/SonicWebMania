import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_fungipults import placements,load_sprite

def row(slot,direction,extent,speed,weight):
    values=dict(filter=255,dir=direction,extent=extent,speed=speed,hasWeight=weight)
    return slot,100*65536,200*65536,{md5(k):v.to_bytes(4,'little') for k,v in values.items()}

class Tests(unittest.TestCase):
    def test_schema(self):
        scene=SimpleNamespace(entities={'Fungipult':[row(1,0,24,3,1),row(2,1,16,2,0)]})
        a,b=placements(scene)
        self.assertEqual((a.direction,a.extent,a.speed,a.has_weight),(0,24,3,True))
        self.assertEqual((b.direction,b.extent,b.speed,b.has_weight),(1,16,2,False))
        scene.entities['Fungipult'].append(row(3,0,24,0,1))
        with self.assertRaises(ValueError):placements(scene)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    for act,count in [('1',2),('2',5)]:
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert len(rows)==count
        assert all((r.direction,r.extent,r.speed,r.has_weight)==(0,24,3,True) for r in rows)
        print(f'MHZ{act}: {count} original Fungipult placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
