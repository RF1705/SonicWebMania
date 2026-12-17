import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_vinetraps import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,count):
            return slot,100*65536,200*65536,{md5('filter'):b'\xff',md5('count'):bytes([count])}
        stage=SimpleNamespace(entities={'VineTrap':[row(1,8),row(2,12)]})
        self.assertEqual([r.count for r in placements(stage)],[8,12])
        stage.entities['VineTrap'].append(row(3,0))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);s=load_sprite(p)
    assert list(s.animations)[0]=='Jalapeño Slice'
    expected={'1':[(877,9184,1728),(878,11448,1072),(879,13136,1498)],
              '2':[(984,5008,2176),(985,7880,1344),(986,7896,1480),(987,8928,600)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536) for r in rows]==coords
        assert all(r.count==8 for r in rows)
        print(f'MHZ{act}: {len(rows)} VineTrap placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
