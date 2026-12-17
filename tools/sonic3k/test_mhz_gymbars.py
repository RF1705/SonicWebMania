import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_gymbars import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,t,n,a,no):
            return slot,100*65536,200*65536,{md5(k):v.to_bytes(4,'little') for k,v in dict(filter=255,type=t,size=n,aniID=a,noSwing=no).items()}
        stage=SimpleNamespace(entities={'GymBar':[row(1,0,7,1,0),row(2,1,7,2,1)]})
        self.assertEqual([(r.type,r.size,r.animation,r.no_swing) for r in placements(stage)],[(0,7,1,False),(1,7,2,True)])
        stage.entities['GymBar'].append(row(3,0,0,0,0))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    for act,total,vertical in [('1',14,3),('2',12,2)]:
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert len(rows)==total and sum(r.type==1 for r in rows)==vertical
        assert all(r.size==7 and not r.no_swing for r in rows)
        assert all(r.animation==2 if r.type else r.animation in (0,1) for r in rows)
        print(f'MHZ{act}: {total} GymBar placements, {vertical} vertical')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
