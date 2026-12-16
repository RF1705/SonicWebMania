#!/usr/bin/env python3
"""Act 2 object inventory, native contact and entry-route regression."""
import argparse
import tempfile
from pathlib import Path
from export_aiz import Pack
from act_transition import Act2Geometry
from objects import GameState
from plane_switches import load_switches


def main(pack, probe, screenshot=None):
    g=GameState();scene=Act2Geometry(pack,g)
    assert len(scene.rings.positions)==306
    assert len(scene.springs.positions)==28
    assert {row[0] for row in scene.springs.positions if row[-1]==11}=={11,48,49,50,51}
    assert len(scene.platforms.rows)==26
    assert len(scene.checkpoints.posts)==5
    assert len(load_switches(pack,'3K_AIZ2'))==28
    assert {k:len(v) for k,v in scene.objects.data.items()}=={'ItemBox':22,'Spikes':39,'Cyclone':9}
    assert len(scene.objects.extra.rows)==12
    assert scene.objects.game is g
    # Verify object logic with the new scene's actual placements, not Act 1 slots.
    g.rings=22
    _,x,y=scene.rings.positions[0]
    scene.rings.tick(x,y+12)
    scene.objects.tick(x,y+12,False,len(scene.rings.collected))
    assert g.rings==23
    slot,x,y,kind=next(row for row in scene.objects.data['ItemBox'] if row[-1]==0)
    scene.objects.tick(x,y+12,True,len(scene.rings.collected))
    assert slot in g.broken and g.rings==33
    scene.objects.tick(x,y+12,True,len(scene.rings.collected));assert g.rings==33
    print('Act 2 inventory, shared game state, ring and monitor rewards OK')
    with tempfile.TemporaryDirectory() as tmp:
        for plane in (0,1):
            for name,x,y in [('checkpoint',736,670),('spring',1168,820),('platform',1568,520)]:
                g=GameState();g.rings=22;scene=Act2Geometry(pack,g)
                n=scene.start_native(probe,tmp,x,y,plane)
                try:
                    for _ in range(100):
                        scene.tick(n,0)
                        if n.fired>=0 or n.riding>=0 or scene.checkpoints.active:break
                    if name=='checkpoint':
                        assert scene.checkpoints.active==3
                        g.die();scene.tick(n,0)
                        assert n.state[:2]==(736,720) and g.lives==2
                    elif name=='spring':
                        assert n.fired==3 and not n.state[2]
                        old=n.state[1];scene.tick(n,0);assert n.state[1]<old
                    else:
                        assert n.riding==0 and n.state[2]
                        old=n.state[0]
                        for _ in range(10):scene.tick(n,0)
                        assert n.riding==0 and n.state[0]>old
                finally:n.close()
            print('Plane',plane,': original checkpoint, spring and moving platform contact OK')
        # Same mapped spawn and carried state as the existing handoff test.
        g=GameState();g.rings=22;g.score=100;scene=Act2Geometry(pack,g)
        n=scene.start_native(probe,tmp,128,783,0)
        try:
            previous=128;stuck=0;furthest=128
            for i in range(2600):
                x,y,grounded=n.state
                stuck=stuck+1 if abs(x-previous)<.1 else 0;previous=x
                scene.tick(n,1,grounded and not n.surface_active and (stuck==8 or i%100==50))
                furthest=max(furthest,n.state[0])
                if screenshot and i==600:scene.render(*n.state).resize((848,480)).save(screenshot)
            assert furthest>3400 and g.rings==29 and g.lives==3
            assert scene.boss.active is None
            print(f'Act 2 mapped entry: furthest={furthest:.2f}, rings={g.rings}, lives={g.lives}; boss not reached')
        finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
