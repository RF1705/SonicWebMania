import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_outro import placements

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,f=255):
            values={md5(n):struct.pack('<H',v) for n,v in zip(('targetLayer.id','frontSize','propCount','propSpacing'),(7,16,8,256))}
            values[md5('filter')]=bytes([f])
            values[md5('playerTarget')]=struct.pack('<ii',1633*65536,0)
            return slot,17196*65536,692*65536,values
        stage=SimpleNamespace(entities={'S3K_MHZ2Outro':[row(1039),row(1040,0)]})
        rows=placements(stage)
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0].layer,rows[0].front_size,rows[0].prop_count,rows[0].prop_spacing,rows[0].player_target),(7,16,8,256,(1633*65536,0)))
        stage.entities['S3K_MHZ2Outro'].append(row(1039))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path)
    assert not placements(HydroStage(p,'3K_MHZ','1'))
    rows=placements(HydroStage(p,'3K_MHZ','2'))
    assert len(rows)==1
    r=rows[0]
    assert (r.slot,r.x//65536,r.y//65536,r.layer,r.front_size,r.prop_count,r.prop_spacing,r.player_target)==(1039,17196,692,7,16,8,256,(1633*65536,0))
    print('MHZ2: original outro placement and serialized fields verified')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
