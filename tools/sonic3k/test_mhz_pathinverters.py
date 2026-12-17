import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_pathinverters import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,aid,direction):
            return slot,100*65536,200*65536,{md5('filter'):b'\xff',md5('aniID'):aid.to_bytes(2,'little'),md5('dir'):bytes([direction])}
        stage=SimpleNamespace(entities={'PathInverter':[row(1,0,1),row(2,0,2)]})
        self.assertEqual([r.direction for r in placements(stage)],[1,2])
        stage.entities['PathInverter'].append(row(3,1,0))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={
        '1':[(493,5184,2192,2),(494,13376,1680,1),(495,13504,1168,1),(496,14016,912,2)],
        '2':[(646,2368,1168,1),(647,3776,2064,2),(648,4800,1040,1),(649,7360,1936,1),(650,8128,1936,1),(651,10048,528,2),(652,10432,1168,2)]
    }
    for act,rows in expected.items():
        actual=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536,r.direction) for r in actual]==rows
        print(f'MHZ{act}: {len(actual)} original PathInverter placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
