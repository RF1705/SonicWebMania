#!/usr/bin/env python3
"""Render a deterministic original AIZ1 contact-point trace (not live gameplay)."""
import argparse
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack, export
from plane_switches import write_switches
from test_real_loops import trace, check
from viewer import Scene


def main(pack, probe, output, speed):
    with tempfile.TemporaryDirectory() as tmp:
        fixture, switches = Path(tmp)/'aiz.geo', Path(tmp)/'switches.txt'
        export(pack,fixture)
        write_switches(pack,switches)
        rows = trace(probe,fixture,switches,speed)
        end = check(rows)[-1]
        scene=Scene(pack)
        images=[]
        for r in rows[:end+1]:
            frame=int(r['frame']); x,y=float(r['x']),float(r['y'])
            scene.plane,scene.priority,scene.angle=int(r['plane']),int(r['priority']),int(r['angle'])
            scene.platforms.clock=frame
            scene.sonic.tick(float(r['speed']),True,1)
            if frame%2: continue
            image=scene.render(x,y,True,full_rotation=True)
            # Explicitly label the contact-point replay, not an interactive game build.
            draw=ImageDraw.Draw(image)
            draw.rectangle((0,0,image.width,26),fill=(12,18,30))
            draw.text((5,2),'AIZ1 | original collision geometry | contact-point replay',fill='white')
            draw.text((5,14),f'Frame {frame} | Plane {scene.plane} | {("Floor","Right wall","Ceiling","Left wall")[int(r["mode"])]}',fill='white')
            images.append(image)
        images[0].save(output,save_all=True,append_images=images[1:],duration=[30 if i%3==0 else 35 for i in range(len(images))],loop=0,disposal=2)
        print('Replay frames:',len(images),'output:',output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('output',type=Path);p.add_argument('--speed',type=int,choices=(8,10,12,16),default=10)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.output,a.speed)
