import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_tonbas import placements,load_sprite

class Tests(unittest.TestCase):
    def test_schema(self):
        def row(slot,direction=0,dist=64,speed=4,filter_id=255):
            return slot,100*65536,200*65536,{md5(n):bytes([v]) for n,v in zip(
                ('filter','dir','dist','speed'),(filter_id,direction,dist,speed))}
        stage=SimpleNamespace(entities={'Tonba':[row(1),row(2,1,32,8),row(3,filter_id=0)]})
        self.assertEqual([(r.slot,r.direction,r.distance,r.speed) for r in placements(stage)],[(1,0,64,4),(2,1,32,8)])
        stage.entities['Tonba'].append(row(1))
        with self.assertRaises(ValueError):placements(stage)
        stage.entities['Tonba']=[row(4,2)]
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={
        '1':[(1456,1408),(2384,2528),(2888,1024),(4160,2376),(6536,768),(6592,1264),(7008,1160),(7728,1600),(8208,584),(10672,1408),(14960,1920),(15008,1152)],
        '2':[(2192,1792),(2432,1336),(4520,1536),(4904,1416),(5680,2304),(6032,1376),(6144,1776),(7584,2120),(8176,1088),(8456,704),(8992,1408),(9712,2112),(10960,2176),(14080,1640),(14768,1024)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.x//65536,r.y//65536) for r in rows]==coords
        first=478 if act=='1' else 629
        assert [r.slot for r in rows]==list(range(first,first+len(coords)))
        assert all((r.direction,r.distance,r.speed)==(0,64,4) for r in rows)
        print(f'MHZ{act}: {len(rows)} Tonba placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
