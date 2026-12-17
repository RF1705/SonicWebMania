import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from fbz_folding_doors import SCHEMAS,placements,load_sprites

class Tests(unittest.TestCase):
    def test_schema(self):
        for name,settings in [('FoldingPlatform',(0,512,416,0,120)),('TwistingDoor',(2,5,0,1,0,1))]:
            fields={md5(n):struct.pack('<'+t,v) for (n,t),v in zip(SCHEMAS[name],settings)}
            fields[md5('filter')]=b'\xff'
            s=SimpleNamespace(entities={name:[(1,0,0,fields)]})
            self.assertEqual(placements(s,name)[0].settings,settings)
            s.entities[name].append((1,0,0,fields))
            with self.assertRaises(ValueError):placements(s,name)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprites(p)
    fold={'1':[(851,6800,1648,416,0),(852,6800,1456,288,0),(853,6896,1360,224,1),
               (854,6896,1552,352,1),(855,6928,360,352,0),(856,6928,520,480,0),(857,7024,440,416,1)],
          '2':[(415,3728,952,320,0),(416,3728,1136,448,0),(418,3824,856,256,1),(419,3824,1048,384,1)]}
    door={'1':[(770,5212,904,1,4,0,0),(771,6084,904,2,3,1,0),(772,7160,228,0,1,0,0),(773,7224,2148,0,2,0,0)],
          '2':[(508,1816,2530,0,17,0,0),(509,2328,1698,0,1,0,0),(510,2920,2274,0,2,0,0),
               (511,3224,2018,0,15,0,0),(512,3900,1224,2,3,0,0),(513,5912,1506,0,4,0,0),
               (514,6536,2352,2,5,1,1),(515,6576,2264,2,5,1,1),(516,6760,1826,0,6,0,0),
               (517,6848,1608,2,7,1,0),(518,7528,1888,0,8,0,0),(519,7912,1888,0,9,0,0),
               (520,8136,1568,0,10,1,0),(521,8168,1568,0,10,0,0),(522,8296,2016,0,11,0,0),
               (523,8892,520,2,12,0,0),(524,10528,2696,1,13,0,0),(736,6752,2660,0,16,0,0)]}
    for act in ('1','2'):
        s=HydroStage(p,'3K_FBZ',act)
        assert [(r.slot,r.x//65536,r.y//65536,r.settings) for r in placements(s,'FoldingPlatform')]==[
            (slot,x,y,(0,512,offset,direction,120)) for slot,x,y,offset,direction in fold[act]]
        assert [(r.slot,r.x//65536,r.y//65536,r.settings) for r in placements(s,'TwistingDoor')]==[
            (slot,x,y,(t,tag,0,direction,0,mirror)) for slot,x,y,t,tag,direction,mirror in door[act]]
        print(f'FBZ{act}: {len(fold[act])} folding platforms and {len(door[act])} twisting doors')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
