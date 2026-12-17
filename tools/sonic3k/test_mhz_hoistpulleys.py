import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_hoistpulleys import placements,load_sprite

class Tests(unittest.TestCase):
    def test_signed_vectors(self):
        v={md5(k):n.to_bytes(4,'little') for k,n in dict(filter=255,limit=496,speedPull=4,speedMove=2).items()}
        for i,(x,y) in enumerate(((-50,5),(50,5),(0,40))):
            v[md5(f'root[{i}]')]=struct.pack('<ii',x*65536,y*65536)
            v[md5(f'extent[{i}]')]=struct.pack('<ii',0,64*65536)
            v[md5(f'teeth[{i}]')]=bytes([(3,6,7)[i]])
        stage=SimpleNamespace(entities={'HoistPulley':[(1,0,0,v)]})
        row,=placements(stage)
        self.assertEqual(row.roots[0],(-50*65536,5*65536))
        self.assertEqual(row.teeth,(3,6,7))
        v[md5('speedPull')]=b'\0'
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={'1':[(868,4464,1728,496),(869,6256,1456,224),(870,11248,1776,416),(871,14832,1328,352)],
              '2':[(977,4208,1680,192),(978,5872,2240,496),(979,8048,1008,288),(980,14320,1504,656)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.slot,r.x//65536,r.y//65536,r.limit) for r in rows]==coords
        for r in rows:
            assert (r.pull,r.move,r.teeth)==(4,2,(3,6,7))
            assert r.roots==tuple((x*65536,y*65536) for x,y in ((-50,5),(50,5),(0,40)))
            assert r.extents==((0,64*65536),)*3
        print(f'MHZ{act}: {len(rows)} HoistPulley placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
