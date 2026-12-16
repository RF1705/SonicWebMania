#!/usr/bin/env python3
"""Exercise the shared AIZ object manager with the actual local pack."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from objects import Objects


def main(pack):
    first=Objects(pack)
    second=Objects(pack,'3K_AIZ2')
    assert not first.meramora.rows and len(first.extra.rows)==7
    assert len(second.meramora.rows)==14 and len(second.extra.rows)==12
    assert {k:len(v) for k,v in second.data.items()}=={'ItemBox':22,'Spikes':39,'Cyclone':9}
    for row in second.meramora.rows:
        obj=Objects(pack,'3K_AIZ2');g=obj.game;g.rings=10
        slot,_,_,_=row
        hx,hy=obj.meramora.segments(row,1)[0]
        obj.tick(hx,hy+12,True,0)
        assert g.defeated=={slot} and g.score==100 and g.rings==10 and not g.pending,(slot,g.defeated,g.score,g.rings,g.pending)
        obj.tick(hx,hy+12,True,0)
        assert g.score==100
    # The next route obstruction lies directly beside spike slots 401/402.
    obj=Objects(pack,'3K_AIZ2');g=obj.game;g.rings=7
    for slot,x,y in obj.data['Spikes']:
        if slot==401:break
    assert (slot,x,y)==(401,7952,1860)
    obj.tick(x,y,True,0)
    assert g.rings==0 and g.pending==8 and g.lives==3
    g.pending=0
    obj.tick(x,y,True,0)
    assert g.lives==3 and not g.pending
    # A full object-manager draw should render the Meramora at slot 497,
    # then omit only that enemy after defeat, without changing stage data.
    obj=Objects(pack,'3K_AIZ2');g=obj.game
    row=next(row for row in obj.meramora.rows if row[0]==497)
    _,x,y,_=row
    before=Image.new('RGBA',(320,240));after=before.copy()
    obj.draw(before,int(x)-160,int(y)-120)
    g.defeated.add(497);obj.draw(after,int(x)-160,int(y)-120)
    assert before.tobytes()!=after.tobytes()
    assert len(obj.meramora.rows)==14
    assert 497 not in first.game.defeated
    print('Shared object manager: stage isolation, all 14 Meramora defeats, one-time reward, spike contact, immunity and render integration OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path)
    main(Pack(p.parse_args().pack))
