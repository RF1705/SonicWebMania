#!/usr/bin/env python3
"""Exercise the original StarPost, respawn and fatal fall through the viewer."""
import argparse
import struct
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from viewer import Native, Scene, advance


def main(pack, probe, screenshot=None):
    scene=Scene(pack)
    assert scene.checkpoints.posts==[(14,10104.0,592.0,2,0)]
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'aiz.geo'; export(pack,f)
        n=Native(probe,f,0)
        try:
            n.tick(0,action=4); assert n.state[:2]==(5264,1052)
        finally: n.close()
        data=bytearray(f.read_bytes());struct.pack_into('<ii',data,12,10080*65536,600*65536);f.write_bytes(data)
        for plane in (0,1):
            scene=Scene(pack);n=Native(probe,f,plane)
            try:
                for _ in range(90):
                    advance(scene,n,1)
                    if n.checkpoint_saved: break
                assert scene.checkpoints.active==2 and n.checkpoint_saved
                g=scene.objects.game
                # Fatal enemy contact, with no shield or rings.
                g.rings=0;g.hurt(1);assert g.lives==2 and g.pending==4
                advance(scene,n,0)
                assert n.state[:2]==(10104,624) and n.plane==plane and g.lives==2
                for _ in range(10): advance(scene,n,0)
                assert n.state[2] and scene.checkpoints.active==2
                if screenshot and plane==0: scene.render(*n.state).resize((848,480)).save(screenshot)
            finally: n.close()
        print('Original StarPost activation, respawn on both planes and landing OK')
        # Empty synthetic scene: native fall must become exactly one lost life.
        f.write_bytes(b'S3KGEO1\0'+struct.pack('<HHii',16,16,96*65536,200*65536)+bytes(2*1024*38)+b'\xff\xff'*(2*16*16))
        scene=Scene(pack);n=Native(probe,f,0)
        try:
            g=scene.objects.game;g.rings=12;g.shield=1;g.invincible=1000
            for _ in range(150):
                advance(scene,n,0)
                if n.fallen: break
            assert n.fallen and g.lives==2 and not (g.rings or g.shield or g.invincible)
            advance(scene,n,0); assert g.lives==2 and not n.fallen
            g.die();g.die();assert g.lives==1
            advance(scene,n,0);g.die();assert g.lives==0
            state=n.state;advance(scene,n,1);assert n.state==state
        finally:n.close()
        print('Fatal fall bypasses shield/invulnerability, single life lost, Game Over stops input OK')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve(),a.screenshot)
