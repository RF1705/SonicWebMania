#!/usr/bin/env python3
"""Local AIZ object inventory and experimental game-state checks."""
import argparse
from pathlib import Path
from export_aiz import Pack, export
from objects import Objects, GameState
from viewer import Native
import tempfile


def main(pack, probe):
    o=Objects(pack); g=o.game
    assert {k:len(v) for k,v in o.data.items()}=={'ItemBox':11,'Spikes':7,'Cyclone':3}
    slot,x,y,kind=next(row for row in o.data['ItemBox'] if row[3]==0)
    o.tick(x,y+12,False,0); assert slot not in g.broken
    o.tick(x,y+12,True,0); assert g.rings==10 and slot in g.broken
    o.tick(x,y+12,True,0); assert g.rings==10
    g.collect(3); assert g.rings==13
    g.powerup(10000,3); assert g.shield==3
    g.hurt(-1); assert g.shield==0 and g.rings==13 and g.pending==8
    g.hurt(-1); assert g.rings==13
    g.immunity=0; g.hurt(1); assert g.rings==0 and g.pending==8
    g.collect(3); assert g.rings==0
    g.collect(4); assert g.rings==1
    g.immunity=0; g.powerup(10001,5); g.hurt(1); assert g.rings==1
    g.invincible=1; g.tick(); assert g.invincible==0
    g.powerup(10002,6); assert g.speed==1200
    g.powerup(10003,7); assert g.lives==4
    g.rings=0; g.hurt(1); assert g.lives==3 and g.pending==4 and g.speed==0
    o.game=GameState(); slot,x,y,_=o.data['Cyclone'][0]
    o.tick(x,y+12,True,0); assert slot in o.game.defeated and o.game.score==100
    o.tick(x,y+12,True,0); assert o.game.score==100
    o.game=GameState(); _,x,y=o.data['Spikes'][0]; o.game.rings=5
    o.tick(x,y+4,True,0); assert o.game.rings==0 and o.game.pending==8
    with tempfile.TemporaryDirectory() as tmp:
        fixture=Path(tmp)/'aiz.geo'; export(pack,fixture)
        n=Native(probe,fixture,0)
        try:
            n.tick(-1,action=8); assert n.vx==-3 and not n.state[2]
            n.tick(0,action=4); assert n.state[:2]==(5264,1052) and n.vx==0
            # Compare the first airborne acceleration with/without shoes.
            n.tick(1,boosted=True); fast=n.vx
            n.tick(0,action=4); n.tick(1); assert fast>n.vx
        finally: n.close()
    print('11 boxes, 7 static spikes, 3 Cyclones; rewards, shield, immunity, ring loss, life loss, enemy defeat, knockback, reset and speed checks OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe',type=Path); p.add_argument('pack',type=Path)
    a=p.parse_args(); main(Pack(a.pack),a.probe.resolve())
