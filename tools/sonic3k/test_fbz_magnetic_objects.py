import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from fbz_magnetic_objects import placements,load_ball_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        p=(1,100*65536,200*65536,{md5('filter'):b'\xff',md5('length'):struct.pack('<i',208)})
        b=(2,0,0,{md5('filter'):b'\xff'})
        stage=SimpleNamespace(entities={'MagPlatform':[p],'MagSpikeBall':[b]})
        self.assertEqual(placements(stage,'MagPlatform')[0].length,208)
        self.assertIsNone(placements(stage,'MagSpikeBall')[0].length)
        stage.entities['MagPlatform'].append(p)
        with self.assertRaises(ValueError):placements(stage,'MagPlatform')

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_ball_sprite(p)
    platforms={'1':[(665,4288,864,208),(666,4800,864,208),(675,9024,1632,208),(676,9152,1632,208),
                    (677,9536,1376,208),(678,10964,2144,208),(679,11212,2144,208)],
               '2':[(436,7232,1888,208),(437,7360,1888,208),(438,7360,2272,208),(440,7488,2272,208),
                    (444,8384,2272,208),(446,9056,2400,192),(447,9248,2400,192),(448,9440,2400,192),
                    (449,9632,2400,192),(454,10176,2912,208),(455,10304,1920,208),(456,10304,2912,208),(457,10432,1920,208)]}
    balls={'1':[(667,5464,2292),(668,5568,2292),(669,5672,2292),(670,7488,2164),(671,7552,2164),
                (672,7616,2164),(673,7936,2164),(674,8000,2164)],
           '2':[(402,3104,1268),(404,3168,1268),(409,3360,1268),(411,3424,1268),(431,6336,1524),(432,6480,1544)]}
    for act in ('1','2'):
        s=HydroStage(p,'3K_FBZ',act)
        assert [(r.slot,r.x//65536,r.y//65536,r.length) for r in placements(s,'MagPlatform')]==platforms[act]
        assert [(r.slot,r.x//65536,r.y//65536) for r in placements(s,'MagSpikeBall')]==balls[act]
        print(f'FBZ{act}: {len(platforms[act])} platforms, {len(balls[act])} balls')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
