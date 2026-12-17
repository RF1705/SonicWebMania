import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_kekkos import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,d,p,f=255):
            return slot,100*65536,200*65536,{md5('filter'):bytes([f]),
                md5('dir'):bytes([d]),md5('parameter'):struct.pack('<I',p)}
        stage=SimpleNamespace(entities={'Kekko':[row(1,0,0),row(2,1,3),row(3,0,0,0)]})
        self.assertEqual([(r.slot,r.direction,r.parameter) for r in placements(stage)],[(1,0,0),(2,1,3)])
        stage.entities['Kekko'].append(row(1,0,0))
        with self.assertRaises(ValueError):placements(stage)
        stage.entities['Kekko']=[row(4,0,4)]
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected=[(1704,1304,0,0),(3024,2040,0,1),(5136,2136,0,0),
        (5488,2408,0,3),(6496,2200,0,3),(7136,1880,0,3),(7424,2136,1,0),
        (8192,792,0,2),(8512,1368,0,0),(8792,1112,0,3),(10328,728,0,2),
        (13528,1304,1,0),(14448,1564,0,2)]
    assert not placements(HydroStage(p,'3K_MHZ','1'))
    rows=placements(HydroStage(p,'3K_MHZ','2'))
    assert [(r.x//65536,r.y//65536,r.direction,r.parameter) for r in rows]==expected
    assert [r.slot for r in rows]==list(range(947,960))
    print('MHZ1: 0 Kekko placements; MHZ2: 13 Kekko placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
