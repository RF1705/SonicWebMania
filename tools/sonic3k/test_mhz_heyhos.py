import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_heyhos import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,kind,test=0,filter_id=255):
            return slot,100*65536,200*65536,{md5('filter'):bytes([filter_id]),
                md5('type'):bytes([kind]),md5('testMode'):struct.pack('<I',test)}
        stage=SimpleNamespace(entities={'HeyHo':[row(1,0),row(2,1,1),row(3,2,0,0)]})
        self.assertEqual([(r.slot,r.kind,r.test_mode) for r in placements(stage)],[(1,0,False),(2,1,True)])
        stage.entities['HeyHo'].append(row(1,1))
        with self.assertRaises(ValueError):placements(stage)
        stage.entities['HeyHo']=[row(4,4)]
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={'1':[(880,17320,1842,0,False),(881,17328,1904,1,False),(882,17840,1904,1,True)],
              '2':[(988,432,1904,1,True)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536,r.kind,r.test_mode) for r in rows]==coords
        print(f'MHZ{act}: {len(rows)} HeyHo placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
