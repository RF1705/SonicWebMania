#!/usr/bin/env python3
"""Original placements, preview boss state and real geometry jump contact."""
import argparse
import tempfile
from pathlib import Path
from export_aiz import Pack
from act_transition import Act2Geometry
from firebreath import FireBreath
from objects import GameState
from viewer import Native


def main(pack, probe, screenshot=None):
    g=GameState();scene=Act2Geometry(pack,g);b=scene.boss
    assert b.placements==((615,4480,824),(625,4448,1244))
    b.tick(0,0,False,g);assert b.active is None
    # State-machine test: use current boss coordinates for deliberate contacts.
    b.tick(4350,860,False,g);assert b.active[0]==615
    g.rings=10
    b.tick(b.x,b.y+12,False,g);assert g.rings==0 and g.pending==8
    g.pending=0;g.immunity=0
    b.tick(4350,860,False,g)
    for hp in range(b.HIT_POINTS-1,-1,-1):
        assert b.tick(b.x,b.y+12,True,g) in (-1,1) and b.hp==hp
        if hp:
            for _ in range(b.HIT_DELAY+2):
                b.tick(b.x,b.y+12,True,g)
            assert b.hp==hp, 'continuous overlap must not count twice'
            b.tick(4350,860,False,g)
    assert b.defeated and g.score==b.REWARD and not b.shots and g.defeated=={615}
    for _ in range(60):b.tick(b.x,b.y+12,True,g)
    assert g.score==b.REWARD and b.explosion==0
    # Projectile timing, hit and removal, using the original bomb sprites.
    g=GameState();b=FireBreath(pack,scene.entities['FireBreath'])
    for _ in range(60):b.tick(4350,860,False,g)
    assert len(b.shots)==1
    sx,sy,vx,vy,_=b.shots[0];g.shield=1
    b.tick(sx+vx,sy+vy+12,False,g)
    assert g.shield==0 and g.pending==8 and not b.shots
    print('Boss state: selection, contact damage, cooldown, separation, defeat reward and projectile hit OK')
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'boss.geo'
        for slot,x,y in scene.entities['FireBreath']:
            for plane in (0,1):
                g=GameState();g.rings=22;scene=Act2Geometry(pack,g)
                scene.fixture(f,x-50,y+30);n=Native(probe,f,plane)
                try:
                    for i in range(120):
                        scene.tick(n,1 if i>30 else 0,i==30)
                        if screenshot and slot==615 and plane==0 and i==55:
                            scene.render(*n.state).resize((848,480)).save(screenshot)
                        if scene.boss.hp<scene.boss.HIT_POINTS:break
                    assert scene.boss.active[0]==slot and scene.boss.hp==5 and scene.bounce
                    assert g.lives==3 and g.rings==22
                    direction=scene.bounce;scene.tick(n,0)
                    assert n.vx==direction*3 and not n.state[2]
                    g.die();scene.tick(n,0)
                    assert scene.boss.active is None or scene.boss.hp==6
                    assert g.lives==2 and n.state[:2]==(x-50,y+30)
                    print('Original boss',slot,'plane',plane,': normal jump hit, bounce and death reset OK at frame',i)
                finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
