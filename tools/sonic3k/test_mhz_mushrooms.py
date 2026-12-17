"""Mushroom placement regression, optional owned archive check."""
import argparse
import unittest
from pathlib import Path
from types import SimpleNamespace
from export_aiz import md5
from mhz_mushrooms import placements,load_sprite


def row(slot,aid,link,dg,ignore):
    values=dict(filter=255,aniID=aid,aniTileCF=link,dg=dg,ignore=ignore)
    return (slot,32*65536,64*65536,{md5(k):v.to_bytes(4,'little') for k,v in values.items()})


class MushroomTests(unittest.TestCase):
    def test_schema(self):
        scene=SimpleNamespace(entities={'Mushroom':[row(1,0,1,7,0),row(2,1,2,3,1)]})
        a,b=placements(scene)
        self.assertEqual((a.ani_id,a.tile_link,a.draw_group,a.ignore),(0,1,7,False))
        self.assertEqual((b.x,b.y,b.ani_id,b.tile_link,b.draw_group,b.ignore),(32*65536,64*65536,1,2,3,True))
        scene.entities['Mushroom'].append(row(3,2,1,7,0))
        with self.assertRaises(ValueError):placements(scene)


def real(path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    from collections import Counter
    p=Pack(path)
    load_sprite(p)
    for act,counts,ignored in [('1',{0:56,1:62},2),('2',{0:43,1:50},0)]:
        rows=placements(HydroStage(p,'3K_MHZ',act))
        assert dict(Counter(r.ani_id for r in rows))==counts
        assert sum(r.ignore for r in rows)==ignored
        print(f'MHZ{act}: {len(rows)} Mushroom placements and original sprite IDs OK')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
