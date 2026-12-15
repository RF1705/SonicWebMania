#!/usr/bin/env python3
"""Deterministic AIZ1 route smoke test from original spawn, all fixtures enabled."""
import argparse
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from plane_switches import write_switches
from viewer import Native, Scene, advance
from cylinders import write_cylinders


def main(pack, probe, screenshot=None, extended=False, cylinder=False):
    scene=Scene(pack)
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t,c,w,r,z,l=(Path(tmp)/name for name in ('geo','springs','platforms','switches','collapse','walls','ropes','zips','logs'))
        export(pack,f)
        for obj,path in ((scene.springs,s),(scene.platforms,p),(scene.collapses,c),(scene.walls,w),(scene.ropes,r),(scene.zips,z),(scene.logs,l)):
            obj.write(path)
        write_switches(pack,t)
        cy=Path(tmp)/"cylinders"
        if cylinder: write_cylinders(pack,cy)
        n=Native(probe,f,0,s,p,t,surface=True,collapses=c,walls=w,ropes=r,zips=z,logs=l,cylinders=cy if cylinder else None)
        try:
            assert n.state[:2]==(5264,1052)
            previous=n.state[0]; stuck=0; furthest=previous
            charge_frames=0; released=False; modes=set(); planes=set(); fired=set()
            best_image=None
            second_charge=0; second_release=False; climbed=False; after_ramp=False
            cylinder_phases=set(); cylinder_priorities=set(); cylinder_exit=False
            for i in range(2800 if cylinder else 2200):
                g=scene.objects.game
                if g.lives<=0:break
                x,y,grounded=n.state
                stuck=stuck+1 if abs(x-previous)<.1 else 0
                previous=x
                jump=grounded and n.cylinder<0 and not n.surface_active and (stuck==8 or i%100==50)
                if extended and 10800<=x<=11400: jump=False
                # Brake and charge a spindash on the lower approach to the
                # first loop, using only normal viewer input commands.
                if not released and 8650<=x<8900 and grounded and not n.rolling:
                    if abs(n.vx)>=.95: advance(scene,n,0)
                    elif charge_frames<8:
                        advance(scene,n,1,charge_frames%2==0,True);charge_frames+=1
                    else:
                        assert n.charge==8
                        advance(scene,n,1);released=True
                elif extended and not second_release and 10600<=x<11085 and grounded and not n.rolling:
                    if abs(n.vx)>=.95: advance(scene,n,0)
                    elif second_charge<8:
                        advance(scene,n,1,second_charge%2==0,True);second_charge+=1
                    else:
                        assert n.charge==8
                        advance(scene,n,1);second_release=True
                else:advance(scene,n,1,jump)
                x,y,grounded=n.state
                if n.surface_active and 8700<x<8940:
                    modes.add(n.surface_mode);planes.add(n.plane)
                if n.surface_active and n.surface_mode==1 and 11095<=x<=11105 and y<900: climbed=True
                if climbed and x>11400 and not n.surface_active: after_ramp=True
                if n.cylinder>=0:
                    cylinder_phases.add(n.cylinder_phase)
                    if n.cylinder_phase==2:
                        cylinder_priorities.add(n.priority)
                        if screenshot and 970<y<973: scene.render(*n.state).resize((848,480)).save(screenshot.with_name("sonic3k-cylinder.png"))
                elif cylinder_phases=={1,2,3} and x>11668 and grounded: cylinder_exit=True
                if n.fired>=0:fired.add(n.fired)
                if x>furthest:
                    furthest=x
                    if screenshot and x>11050:best_image=scene.render(*n.state)
                if cylinder and cylinder_exit and x>=12750: break
            assert released and modes==set(range(4)) and planes=={0,1},(released,modes,planes)
            assert furthest>11000 and g.lives==3,(furthest,g.lives)
            if extended:
                assert second_release and climbed and after_ramp and furthest>11600,(second_release,climbed,after_ramp,furthest)
                print("Extended route: steep wall ascent, exit to lower path and continued normal movement OK")
            if cylinder:
                assert cylinder_phases=={1,2,3} and cylinder_priorities=={0,1} and cylinder_exit and furthest>=12750,(cylinder_phases,cylinder_priorities,cylinder_exit,furthest)
                print("Cylinder: approach, spiral ascent, top exit, both draw priorities and subsequent ground movement OK")
            if screenshot and best_image is not None:best_image.resize((848,480)).save(screenshot)
            print(f'Original spawn, all fixtures: max x={furthest:.2f}; rings={g.rings}; lives={g.lives}; score={g.score}; springs fired={sorted(fired)}')
            print('First loop: all four surface modes and both planes; checkpoint:',scene.checkpoints.active)
            print('Route smoke test passed; boss/full act completion is NOT verified')
        finally:n.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    p.add_argument('--extended',action='store_true',help='Test a second spindash and steep wall traversal')
    p.add_argument('--cylinder',action='store_true',help='Continue through the AIZ cylinder (implies --extended)')
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot,a.extended or a.cylinder,a.cylinder)
