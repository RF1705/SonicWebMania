#!/usr/bin/env python3
"""Run native wall mask tests against the owned HCZ2 archive."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from export_aiz import Pack
from hcz_stage import HydroStage
from hcz_wall import MovingWall


def main(pack,probe):
    s=HydroStage(pack,'3K_HCZ2');w=MovingWall(s)
    with tempfile.TemporaryDirectory() as tmp:
        geo,tiles=(Path(tmp)/name for name in ('hcz2.geo','move.tiles'))
        s.fixture(geo)
        tiles.write_text(str(len(w.tiles))+'\n'+''.join(f'{x} {y} {t}\n' for (x,y),t in w.tiles.items()))
        subprocess.run([str(probe),str(geo),str(tiles)],check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve())
