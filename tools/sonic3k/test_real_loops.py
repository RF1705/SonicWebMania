#!/usr/bin/env python3
"""Local AIZ1 double-loop contact-point regression; no game assets shipped."""
import argparse
import csv
import io
import subprocess
import tempfile
from pathlib import Path
from export_aiz import Pack, export
from plane_switches import write_switches


def trace(probe, fixture, switches, speed, frames=250):
    args = [str(probe), str(fixture), '0', '10480', '750', '0', '160', 'ride', '-1', str(speed), str(frames)]
    if switches is not None:
        args.append(str(switches))
    output = subprocess.check_output(args, text=True)
    return list(csv.DictReader(io.StringIO(output)))


def check(rows):
    """Find both ceilings, both side walls and the return to plane A on exit."""
    exits = []
    for center, top in ((10624, 640), (11008, 768)):
        local = [r for r in rows if abs(float(r['x'])-center)<112 and top-8<=float(r['y'])<=top+180 and r['attached']=='1']
        assert {r['mode'] for r in local} == {'0','1','2','3'}, (center, 'missing mode')
        ceiling = [r for r in local if r['mode']=='2']
        assert ceiling[0]['plane']=='0' and ceiling[-1]['plane']=='1', (center, 'missing ceiling plane switch')
        exit_row = next(r for r in rows if int(r['frame'])>int(ceiling[-1]['frame']) and float(r['x'])>center+180)
        assert exit_row['plane']=='0' and exit_row['mode']=='0', (center, exit_row)
        assert all(r['attached']=='1' for r in rows[:int(exit_row['frame'])+1]), (center,'lost contact before exit')
        exits.append(int(exit_row['frame']))
    return exits


def main(pack, probe):
    with tempfile.TemporaryDirectory() as tmp:
        fixture, switches = Path(tmp)/'aiz.geo', Path(tmp)/'switches.txt'
        export(pack,fixture)
        write_switches(pack,switches)
        for speed in (8,10,12,16):
            rows=trace(probe,fixture,switches,speed)
            print('speed',speed,'both original loops OK; exit frames',check(rows))
        slow=trace(probe,fixture,switches,6)
        assert any(r['attached']=='0' for r in slow) and not any(r['mode']=='2' for r in slow), 'slow control'
        no_switch=trace(probe,fixture,None,10)
        assert any(r['attached']=='0' for r in no_switch), 'no-switch control'
        print('Low-speed and no-switch control cases OK')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe',type=Path);p.add_argument('pack',type=Path)
    a=p.parse_args();main(Pack(a.pack),a.probe.resolve())
