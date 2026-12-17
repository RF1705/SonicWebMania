import argparse
import struct
import unittest
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
from export_aiz import md5
from mhz_jetmobiles import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,kind,filter_id=255):
            return slot,100*65536,200*65536,{md5('filter'):bytes([filter_id]),md5('type'):bytes([kind]),
                md5('subtype'):b'\x03',md5('zdepth'):struct.pack('<i',9),md5('offset'):struct.pack('<ii',-5,10)}
        stage=SimpleNamespace(entities={'JetMobile':[row(1,0),row(2,2),row(3,3,0)]})
        rows=placements(stage)
        self.assertEqual([(r.kind,r.subtype,r.zdepth,r.offset) for r in rows],[(0,3,9,(-5,10)),(2,3,9,(-5,10))])
        stage.entities['JetMobile'].append(row(1,1))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    assert not placements(HydroStage(p,'3K_MHZ','1'))
    rows=placements(HydroStage(p,'3K_MHZ','2'))
    assert [r.slot for r in rows]==[996,997,*range(1008,1036)]
    assert Counter(r.kind for r in rows)=={0:1,1:1,2:27,3:1}
    assert [(r.slot,r.x//65536,r.y//65536,r.subtype,r.zdepth) for r in rows if r.kind!=2]==[
        (996,15760,804,3,9),(997,15780,724,0,0),(1008,16184,728,4,0)]
    print('MHZ1: 0 JetMobile entries; MHZ2: 30 JetMobile entries')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
