import argparse
import struct
import unittest
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
from export_aiz import md5
from fbz_magnets import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,f=255):
            fields={md5(n):struct.pack('<H',v) for n,v in zip(('interval','intervalOffset','duration'),(600,0,300))}
            fields.update({md5(n):struct.pack('<i',v) for n,v in zip(('height','shieldRange','invisible'),(112,80,1))})
            fields[md5('filter')]=bytes([f])
            return slot,100*65536,200*65536,fields
        stage=SimpleNamespace(entities={'ElectroMagnet':[row(1),row(2,0)]})
        rows=placements(stage)
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0].interval,rows[0].height,rows[0].shield_range,rows[0].invisible),(600,112,80,True))
        stage.entities['ElectroMagnet'].append(row(1))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    for act,slots,heights in [('1',[*range(395,413),692,693,694],{112:10,144:5,368:6}),
                              ('2',list(range(468,496)),{112:16,176:2,368:8,400:2})]:
        rows=placements(HydroStage(p,'3K_FBZ',act))
        assert [r.slot for r in rows]==slots
        assert Counter(r.height for r in rows)==heights
        assert all((r.interval,r.interval_offset,r.duration,r.shield_range,r.invisible)==(600,0,300,0,False) for r in rows)
        print(f'FBZ{act}: {len(rows)} original ElectroMagnet placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
