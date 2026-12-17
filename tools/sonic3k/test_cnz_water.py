#!/usr/bin/env python3
"""Pool-only water regression using the owned local shared water sprites."""
import argparse
import struct
from pathlib import Path
from export_aiz import Pack,md5
from water import WaterState
from objects import GameState


def main(pack):
    def row(slot,x,y,kind,width,height):
        values={md5('filter'):b'\xff',md5('type'):bytes([kind]),
                md5('size'):struct.pack('<ii',width*65536,height*65536)}
        return slot,x*65536,y*65536,values
    rows=[row(1,100,200,1,80,100)]
    w=WaterState(pack,rows,dry_level=1024)
    assert w.initial_level==1024
    assert w.pools==[(1,60,150,140,250)]
    assert w.surface_at(100,151)==150
    assert w.surface_at(59,200) is None
    assert w.surface_at(100,250) is None
    g=GameState()
    w.tick(100,140,g);assert not w.underwater
    w.tick(100,180,g);assert w.transition=='enter'
    for _ in range(120):w.tick(100,180,g)
    assert w.air==1680
    w.tick(141,180,g);assert w.transition=='exit' and w.air==1800
    w.tick(100,180,g)
    for _ in range(w.AIR):w.tick(100,180,g)
    assert g.lives==2 and g.pending==4
    w.reset();assert not w.underwater and w.air==1800
    try:WaterState(pack,rows)
    except ValueError:pass
    else:raise AssertionError('Strict Hydrocity mode must require global level')
    print('Pool-only water entry, exit, oxygen, drowning and reset OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
