import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_parashrooms import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,direction):
            return slot,100*65536,200*65536,{md5('filter'):b'\xff',md5('startDir'):bytes([direction])}
        stage=SimpleNamespace(entities={'ParaShroom':[row(1,0),row(2,1)]})
        self.assertEqual([r.start_dir for r in placements(stage)],[0,1])
        stage.entities['ParaShroom'].append(row(3,2))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    for act,expected in [('1',[(867,7616,1382)]),('2',[(966,5232,2070),(967,6576,2145),(968,11056,2150)])]:
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536) for r in rows]==expected
        assert all(r.start_dir==0 for r in rows)
        print(f'MHZ{act}: {len(rows)} original ParaShroom placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
