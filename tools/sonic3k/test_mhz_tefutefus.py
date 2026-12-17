import argparse
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_tefutefus import placements,load_sprite

class Tests(unittest.TestCase):
    def test_vectors(self):
        def row(slot,filter_id=255):
            return slot,100*65536,200*65536,{md5('filter'):bytes([filter_id]),
                md5('accel'):struct.pack('<ii',-65536,67108864),
                md5('speedCap'):struct.pack('<ii',65536,32768)}
        stage=SimpleNamespace(entities={'TefuTefu':[row(1),row(2,0)]})
        rows=placements(stage)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].accel,(-65536,67108864))
        self.assertEqual(rows[0].speed_cap,(65536,32768))
        stage.entities['TefuTefu'].append(row(1))
        with self.assertRaises(ValueError):placements(stage)

def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    p=Pack(path);load_sprite(p)
    expected={'1':[(424,2368),(480,2400),(2336,1464),(2384,1504),(2400,2200),(2456,2272),
        (3616,1536),(3656,1488),(5216,1488),(5232,2440),(5264,1536),(5288,2488),
        (5312,1120),(5344,1088),(7144,1168),(7192,1144),(7528,816),(7560,792),
        (9296,1600),(9392,1616),(13192,1400),(13240,1424),(14640,1376),(14672,1408)],
        '2':[(8056,1376)]}
    for act,coords in expected.items():
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert [(r.x//65536,r.y//65536) for r in rows]==coords
        first=509 if act=='1' else 664
        assert [r.slot for r in rows]==list(range(first,first+len(coords)))
        assert all(r.accel==(67108864,67108864) and r.speed_cap==(65536,65536) for r in rows)
        print(f'MHZ{act}: {len(rows)} TefuTefu placements')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
