import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_mogumogus import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,kind,filter_id=255):
            return slot,100*65536,200*65536,{md5('filter'):bytes([filter_id]),md5('type'):bytes([kind])}
        stage=SimpleNamespace(entities={'MoguMogu':[row(1,0),row(2,1),row(3,2,0)]})
        self.assertEqual([(r.slot,r.kind) for r in placements(stage)],[(1,0),(2,1)])
        stage.entities['MoguMogu'].append(row(1,1))
        with self.assertRaises(ValueError):placements(stage)
        stage.entities['MoguMogu']=[row(4,3)]
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={'1':[(3736,2208),(4192,1856),(4704,2560),(4896,1152),(5088,704),(6144,1600),
        (7520,1440),(7640,1152),(11088,1600),(13528,1408),(14432,1152)],
        '2':[(4312,1600),(10208,1824),(13560,1344)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.x//65536,r.y//65536,r.kind) for r in rows]==[(x,y,k) for x,y in coords for k in (0,1)]
        first=822 if act=='1' else 923
        assert [r.slot for r in rows]==list(range(first,first+len(rows)))
        print(f'MHZ{act}: {len(rows)} MoguMogu objects ({len(coords)} enemy/hole pairs)')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
