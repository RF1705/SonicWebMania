import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from fbz_launchers import placements,load_sprites

class Tests(unittest.TestCase):
    def test_schema(self):
        v={md5('filter'):b'\xff',md5('type'):struct.pack('<i',1)}
        v.update({md5(n):bytes([x]) for n,x in zip(('interval','intervalOffset','direction','missileCount','missileDelay'),(64,0,0,2,16))})
        stage=SimpleNamespace(entities={'FBZMissile':[(837,0,0,v)]})
        self.assertEqual(placements(stage,'FBZMissile')[0].settings,(1,64,0,0,2,16))
        stage.entities['FBZMissile'].append((837,0,0,v))
        with self.assertRaises(ValueError):placements(stage,'FBZMissile')

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprites(p)
    missile=[(2952,400,1,64,0),(2952,452,1,128,0),(7216,312,0,0,0),(7344,312,0,0,112),
             (7472,312,0,0,0),(7600,312,0,0,112),(7728,312,0,0,0),(7856,312,0,0,112),
             (7904,264,2,5,0),(8496,440,0,0,0),(9520,440,0,0,112),(9648,440,0,0,0),
             (9776,440,0,0,112),(9824,392,2,5,0)]
    flames={'1':[(1120,2536,0,0,1),(1120,2552,3,1,0),(1224,2296,3,1,0),(2224,888,1,1,0),
                 (2448,1752,0,1,0),(2784,888,0,0,0),(3672,2041,0,0,1),(7088,1208,0,0,1)],
            '2':[(2048,1272,3,1,0),(3264,1784,0,1,0),(4012,759,3,1,0),(4012,742,0,0,0),
                 (4608,376,3,1,0),(4728,2424,3,1,0),(6952,1528,0,0,0),(8576,488,3,1,0),
                 (8576,504,3,1,0),(8832,1400,3,1,0),(10608,2536,0,0,0),(10608,2552,3,1,0)]}
    for act in ('1','2'):
        s=HydroStage(p,'3K_FBZ',act)
        expected=[(837+i,x,y,(t,n,o,0,2,16)) for i,(x,y,t,n,o) in enumerate(missile)] if act=='1' else []
        assert [(r.slot,r.x//65536,r.y//65536,r.settings) for r in placements(s,'FBZMissile')]==expected
        first=493 if act=='1' else 496
        assert [(r.slot,r.x//65536,r.y//65536,r.settings) for r in placements(s,'FlameSpring')]==[(first+i,x,y,(t,f,a,0)) for i,(x,y,t,f,a) in enumerate(flames[act])]
        print(f'FBZ{act}: {len(expected)} missile objects and {len(flames[act])} flame springs')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
