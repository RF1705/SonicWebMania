import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_uncurlplants import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,direction):
            return slot,100*65536,200*65536,{md5('filter'):b'\xff',md5('dir'):bytes([direction])}
        stage=SimpleNamespace(entities={'UncurlPlant':[row(1,0),row(2,1)]})
        self.assertEqual([r.direction for r in placements(stage)],[0,1])
        stage.entities['UncurlPlant'].append(row(3,2))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={
        '1':[(497,712,2504),(498,1600,1480),(499,2504,2376),(500,3976,1480),(501,5064,1160),(502,8264,648),(503,9928,1224),(504,10952,1416),(505,11008,900),(506,12360,712),(507,14408,1416),(508,14792,1928)],
        '2':[(653,3912,1672),(654,4360,1032),(655,6280,1864),(656,6600,1928),(657,7496,1288),(658,7752,2184),(659,8264,1160),(660,9096,1160),(661,10760,776),(662,11976,2376),(663,14792,648)]
    }
    for act,rows in expected.items():
        actual=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536) for r in actual]==rows
        assert all(r.direction==0 for r in actual)
        print(f'MHZ{act}: {len(actual)} original UncurlPlant placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
