import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from fbz_mines import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,f):return slot,100*65536,200*65536,{md5('filter'):bytes([f])}
        stage=SimpleNamespace(entities={'Mine':[row(1,255),row(2,0)]})
        self.assertEqual([(r.slot,r.x,r.y) for r in placements(stage)],[(1,100*65536,200*65536)])
        stage.entities['Mine'].append(row(1,255))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={
        '1':[(512,472,1408),(513,520,1408),(514,568,1408),(515,1968,2688),(516,2016,2688),(517,2064,2688),
             (518,2352,512),(519,2400,512),(520,2448,512),(521,2976,384),(522,3024,384),(523,3072,384),(524,3120,384),
             (527,3992,512),(528,4040,384),(529,4040,512),(530,4088,384),(531,4088,512),(532,4136,384),
             (533,4136,512),(534,4184,384),(537,6736,256),(538,6784,256),(539,6832,256),(540,6880,256),
             (541,6928,256),(542,6976,256),(543,7024,256),(544,9240,1408),(545,9280,1408),(546,9320,1408),(548,9448,1408)],
        '2':[(385,1720,384),(386,1768,384),(387,1816,384),(388,1864,384),(391,2256,768),(392,2304,768),
             (393,2352,768),(395,2464,1728),(396,2512,1728),(397,2840,1280),(399,2880,1280),(400,2920,1280),
             (401,2960,1280),(403,3128,2432),(405,3168,2432),(406,3208,2432),(408,3344,2432),(410,3384,2432),
             (412,3424,2432),(422,5168,1152),(423,5208,1152),(424,5248,1152),(425,5376,1152),(426,5416,1152),
             (427,5456,1152),(450,9752,2304),(451,9800,2304),(452,9848,2304)]}
    for act,coords in expected.items():
        scene=HydroStage(p,'3K_FBZ',act)
        assert (scene.width,scene.height)=={'1':(12544,3072),'2':(15744,3456)}[act]
        assert [(r.slot,r.x//65536,r.y//65536) for r in placements(scene)]==coords
        print(f'FBZ{act}: {len(coords)} original Mine placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
