#!/usr/bin/env python3
"""Exercise the normal preview controls across both original AIZ1 loops."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from plane_switches import write_switches
from viewer import Native, Scene, advance


def main(pack, probe, output=None):
    scene = Scene(pack)
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        fixture, springs, platforms, switches,c,w,r,z,l = (Path(tmp)/name for name in ('aiz.geo','springs','platforms','switches','collapse','walls','ropes','zips','logs'))
        export(pack, fixture)
        # Debug spawn on the approach, never modify the original pack.
        data = bytearray(fixture.read_bytes())
        struct.pack_into('<ii', data, 12, 10440*65536, 750*65536)
        fixture.write_bytes(data)
        scene.springs.write(springs)
        scene.platforms.write(platforms)
        write_switches(pack, switches)
        for obj,path in ((scene.collapses,c),(scene.walls,w),(scene.ropes,r),(scene.zips,z),(scene.logs,l)): obj.write(path)
        native = Native(probe, fixture, 0, springs, platforms, switches, surface=True,collapses=c,walls=w,ropes=r,zips=z,logs=l)
        def tick(direction, jump=False, down=False):
            advance(scene,native,direction,jump,down)
            if output and native.clock%2==0:
                frames.append(scene.render(*native.state))
        try:
            for _ in range(20): tick(0)
            assert native.state[2] and not native.surface_active
            for _ in range(4): tick(1,True,True);tick(1,False,True)
            assert native.charge==8 and native.crouch
            observed = [set(),set()]
            switched = [set(),set()]
            entered=False
            for i in range(260):
                tick(1)
                x,y,grounded=native.state
                if native.surface_active:
                    entered=True
                    assert grounded
                    for j,center in enumerate((10624,11008)):
                        if abs(x-center)<112:
                            observed[j].add(native.surface_mode)
                            if native.surface_mode==2: switched[j].add(native.plane)
                if entered and not native.surface_active:
                    assert x>11200 and grounded and native.plane==0
                    break
            else: raise AssertionError('No return to normal physics')
            assert observed==[set(range(4)),set(range(4))],observed
            assert switched==[{0,1},{0,1}],switched
            g=scene.objects.game
            assert g.rings>=10 and g.lives==3,(g.rings,g.lives)
            print(f'Both loops, {g.rings} rings, {g.lives} lives; normal physics resumed at x={native.state[0]:.1f} after {i+1} release frames')
            tick(1,True)
            assert not native.state[2]
            for _ in range(90):
                tick(1)
                if native.state[2]: break
            else: raise AssertionError('No landing after exit jump')
            assert native.state[0]>11200 and g.lives==3
            print('Jump and landing after exit OK')
        finally: native.close()
    if output:
        frames[0].save(output,save_all=True,append_images=frames[1:],duration=[30 if i%3==0 else 35 for i in range(len(frames))],loop=0,disposal=2)
        print('Recorded integrated input trace:',output,len(frames),'frames')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--gif',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.gif)
