import argparse
import io
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
from export_aiz import md5
from mhz_flingswings import placements,load_sprite
from sprite_animation import SpriteFile

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,direction):
            return slot,100*65536,200*65536,{md5('filter'):b'\xff',md5('dir'):bytes([direction])}
        stage=SimpleNamespace(entities={'FlingSwing':[row(1,0),row(2,1)]})
        self.assertEqual([r.direction for r in placements(stage)],[0,1])
        stage.entities['FlingSwing'].append(row(3,2))
        with self.assertRaises(ValueError):placements(stage)

    def test_duplicate_names(self):
        def string(s):return bytes([len(s)])+s
        data=b'SPR\0'+struct.pack('<I',2)+b'\x01'+string(b'Test.gif')+b'\0'+struct.pack('<H',2)
        for _ in range(2):
            data+=string(b'Rope')+struct.pack('<HHBB',1,0,0,0)+struct.pack('<BHHHHHHhh',0,1,32,0,0,1,1,0,0)
        img=Image.new('P',(1,1));out=io.BytesIO();img.save(out,format='GIF')
        pack=SimpleNamespace(read=lambda p:data if p.endswith('.bin') else out.getvalue())
        with self.assertRaises(ValueError):SpriteFile(pack,'Test.bin')
        s=SpriteFile(pack,'Test.bin',animation_aliases={1:'RopeAlt'})
        self.assertEqual(s.animation_names,['Rope','Rope'])
        self.assertEqual(list(s.animations),['Rope','RopeAlt'])

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={'1':[(872,5536,640),(873,7072,896),(874,8096,1152),(875,9376,1280),(876,12576,1536)],
              '2':[(981,8096,512),(982,9120,1408)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536) for r in rows]==coords
        assert all(r.direction==0 for r in rows)
        print(f'MHZ{act}: {len(rows)} FlingSwing placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
