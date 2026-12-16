#!/usr/bin/env python3
"""Verify original Meramora placements, segmented patrol and hit rules."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import GameState
from meramora import Meramora


def main(pack):
    assert not Meramora(pack).rows
    m=Meramora(pack,'3K_AIZ2')
    assert [r[0] for r in m.rows]==[485,487,488,490,491,493,497,499,500,506,507,509,511,517]
    assert m.sprites.frame_count==8
    for row in m.rows:
        slot,x,y,_=row
        g=GameState();m.ages[slot]=0
        head=m.segments(row,1)[0]
        m.tick(head[0],head[1]+12,True,g)
        assert slot in g.defeated and g.score==100
        m.tick(head[0],head[1]+12,True,g);assert g.score==100
        g=GameState();g.rings=10;m.ages[slot]=0
        tail=m.segments(row,1)[-1]
        m.tick(tail[0],tail[1]+12,True,g)
        assert slot not in g.defeated and g.rings==0 and g.pending==8
        g=GameState();g.shield=1;m.ages[slot]=0
        m.tick(head[0],head[1]+12,False,g)
        assert g.shield==0 and g.pending==8 and slot not in g.defeated
        g=GameState();m.ages[slot]=0
        m.tick(tail[0],tail[1]+12,False,g)
        assert g.lives==2 and g.pending==4
        m.tick(tail[0],tail[1]+12,False,g);assert g.lives==2
        g=GameState();g.invincible=60;m.ages[slot]=0
        m.tick(head[0],head[1]+12,False,g);assert slot in g.defeated and g.score==100
    row=m.rows[6];slot,x,y,_=row
    m.ages[slot]=0;g=GameState()
    assert m.segments(row,0)!=m.segments(row,24)
    assert m.segments(row,0)==m.segments(row,0)
    m.tick(0,0,False,g);assert m.ages[slot]==0
    before=Image.new('RGBA',(240,144));after=before.copy()
    m.draw(before,int(x)-120,int(y)-72,g)
    m.ages[slot]=24;m.draw(after,int(x)-120,int(y)-72,g)
    assert before.getbbox() and after.getbbox() and before.tobytes()!=after.tobytes()
    g.defeated.add(slot);blank=Image.new('RGBA',(240,144))
    m.draw(blank,int(x)-120,int(y)-72,g);assert not blank.getbbox()
    print('14 original placements, head-only defeat, body damage, shield, death, invincibility, animation and culling OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
