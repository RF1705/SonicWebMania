#!/usr/bin/env python3
"""Original Hydrocity geometry, scene order, ring and switch fixtures."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path
from PIL import Image
from export_aiz import Pack, Reader
from hydrocity import Hydrocity, next_regular_scene
from plane_switches import load_switches


def main(pack, probe=None):
    assert next_regular_scene(pack,'3K_AIZ1')[:2]==('3K_AIZ2','1')
    assert next_regular_scene(pack,'3K_AIZ2')==('3K_HCZ1','1','Hydrocity Zone 1',0)
    assert next_regular_scene(pack,'3K_HCZ1')[:2]==('3K_HCZ2','1')
    try:next_regular_scene(pack,'3K_AIZ2','2')
    except ValueError:pass
    else:raise AssertionError('Boss Attack scene accepted as regular progression')
    h=Hydrocity(pack)
    assert (h.width,h.height,h.entity_count)==(14336,3072,845)
    assert h.spawn==(642*65536,23*65536)
    assert list(h.layers)==['Background','FG Low','FG High','Platform']
    assert {k:len(v) for k,v in h.entities.items()}=={'Player':1,'Water':15,'HCZIntroTunnel':1,'GenericTrigger':1,'ActClear':1,'BigShaker':1,'Ring':440,'PlaneSwitch':54}
    assert len(h.rings.positions)==440 and len(load_switches(pack,h.FOLDER))==54
    for flag,transpose in ((1024,Image.Transpose.FLIP_LEFT_RIGHT),(2048,Image.Transpose.FLIP_TOP_BOTTOM),(3072,Image.Transpose.ROTATE_180)):
        assert h.tile(1|flag).tobytes()==h.tile(1).transpose(transpose).tobytes()
    slot,x,y=h.rings.positions[0]
    h.observe(x,y+12)
    assert slot in h.rings.collected and h.rings_count>0
    before=h.rings_count;h.observe(x,y+12);assert h.rings_count==before
    fresh=Hydrocity(pack);assert fresh.rings_count==0 and not fresh.rings.collected
    assert fresh.render(642,23).size==(424,240)
    assert fresh.render(642,23).tobytes()!=fresh.render(400,790).tobytes()
    with tempfile.TemporaryDirectory() as tmp:
        f,s,p,t=fresh.native_fixtures(Path(tmp))
        data=f.read_bytes();assert data[:8]==b'S3KGEO1\0'
        assert struct.unpack_from('<HHii',data,8)==(896,192,*fresh.spawn)
        r=Reader(pack.read('Data/Stages/3K_HCZ1/TileConfig.bin'),b'TIL\0')
        assert data[20:20+2*1024*38]==r.compressed()
        assert data[20+2*1024*38:]==fresh.layers['FG Low'][3]+fresh.layers['FG High'][3]
        assert not s.read_text() and not p.read_text()
        assert len(t.read_text().splitlines())==54
        if probe:
            out=subprocess.check_output([str(probe),str(f)],text=True)
            assert 'Scene 14336x3072 px, spawn 642,23' in out
            for plane in (0,1):assert f'Plane {plane}: first floor y=1568 (distance 1545 px)' in out
            print(out,end='')
    print('Hydrocity: scene progression, 845 entities, exact geometry fixture, ring collection, tile flips, stage isolation and 54 switch rows OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--geometry-probe',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.geometry_probe.resolve() if a.geometry_probe else None)
