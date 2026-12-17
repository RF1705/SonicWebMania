import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_platshrooms import placements,load_sprite

def row(slot,aid,direction,falls):
    values=dict(filter=255,aniID=aid,dir=direction,falls=falls)
    return slot,100*65536,200*65536,{md5(k):v.to_bytes(4,'little') for k,v in values.items()}

class Tests(unittest.TestCase):
    def test_schema(self):
        scene=SimpleNamespace(entities={'PlatShroom':[row(1,0,1,1),row(2,0,0,0)]})
        a,b=placements(scene)
        self.assertEqual((a.direction,a.falls,b.direction,b.falls),(1,True,0,False))
        scene.entities['PlatShroom'].append(row(3,1,0,0))
        with self.assertRaises(ValueError):placements(scene)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    for act,count,falls in [('1',9,9),('2',6,2)]:
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert len(rows)==count and sum(r.falls for r in rows)==falls
        print(f'MHZ{act}: {count} original PlatShroom placements, {falls} falling')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
