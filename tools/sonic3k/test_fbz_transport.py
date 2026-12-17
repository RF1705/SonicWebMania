import argparse
import struct
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from fbz_transport import SCHEMAS,placements

class Tests(unittest.TestCase):
    def test_schema(self):
        for name,settings in [('Launcher',(1,)),('Crane',(0,357,0,1)),('TetherBall',(0,6,-512,0))]:
            fields={md5(n):struct.pack('<'+t,v) for (n,t),v in zip(SCHEMAS[name],settings)}
            fields[md5('filter')]=b'\xff'
            s=SimpleNamespace(entities={name:[(1,0,0,fields)]})
            self.assertEqual(placements(s,name)[0].settings,settings)
            s.entities[name].append((1,0,0,fields))
            with self.assertRaises(ValueError):placements(s,name)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path)
    from sprite_animation import SpriteFile
    sprite=SpriteFile(p,'3K_FBZ/Crane.bin')
    assert sprite.frame_count==14 and sprite.hitbox_names==()
    assert [(n,len(a.frames)) for n,a in sprite.animations.items()]==[('Crane Open F',3),('Crane Open B',3),('Crane Close F',3),('Crane Close B',3),('Chain',1),('Rail',1)]
    for act in ('1','2'):
        s=HydroStage(p,'3K_FBZ',act)
        l,c,t=(placements(s,n) for n in SCHEMAS)
        assert Counter(r.settings for r in l)==({(0,):5,(1,):1} if act=='1' else {(0,):5})
        assert Counter(r.settings for r in c)==({} if act=='1' else {(0,357,0,0):2,(0,357,0,1):2})
        assert Counter(r.settings for r in t)==({} if act=='1' else {(0,6,-512,0):4,(2,6,-256,256):2})
        assert [(r.slot,r.x//65536,r.y//65536,r.settings) for r in c]==([] if act=='1' else [(724,2504,1176,(0,357,0,1)),(725,2504,1176,(0,357,0,0)),(726,9928,2200,(0,357,0,0)),(727,9928,2200,(0,357,0,1))])
        print(f'FBZ{act}: {len(l)} launchers, {len(c)} cranes, {len(t)} tether balls')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
