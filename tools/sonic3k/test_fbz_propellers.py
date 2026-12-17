import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from fbz_propellers import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,name,v,f=255):
            return slot,100*65536,200*65536,{md5('filter'):bytes([f]),md5(name):struct.pack('<i',v)}
        stage=SimpleNamespace(entities={'Propeller':[row(1,'fanEnabled',1),row(2,'fanEnabled',0,0)],
                                       'PropellerShaft':[row(3,'size',84)]})
        self.assertEqual(placements(stage,'Propeller')[0].value,1)
        self.assertEqual(placements(stage,'PropellerShaft')[0].value,84)
        stage.entities['Propeller'].append(row(1,'fanEnabled',0))
        with self.assertRaises(ValueError):placements(stage,'Propeller')

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    s=HydroStage(p,'3K_FBZ','1')
    expected=[(2568,392),(2824,328),(2824,264),(3208,200),(3208,136),(3464,264),
              (3720,248),(3720,72),(3720,8),(3976,184),(3976,40)]
    assert [(r.slot,r.x//65536,r.y//65536,r.value) for r in placements(s,'Propeller')]==[(477+i,x,y,0) for i,(x,y) in enumerate(expected)]
    shafts=[(2568,444,52),(2824,412,84),(2824,292,28),(3208,164,28),(3208,284,84),(3464,316,52),
            (3720,308,60),(3720,36,28),(3720,156,84),(3976,108,68),(3976,276,92)]
    assert [(r.slot,r.x//65536,r.y//65536,r.value) for r in placements(s,'PropellerShaft')]==[(466+i,*row) for i,row in enumerate(shafts)]
    s=HydroStage(p,'3K_FBZ','2')
    assert not placements(s,'Propeller') and not placements(s,'PropellerShaft')
    print('FBZ1: 11 propellers and 11 shafts; FBZ2: none')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
