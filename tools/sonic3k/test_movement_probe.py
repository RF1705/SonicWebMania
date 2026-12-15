#!/usr/bin/env python3
"""Run movement smoke checks on a locally generated AIZ fixture."""
import argparse
import csv
import io
import subprocess
from pathlib import Path


def run(probe, fixture, plane, mode):
    out = subprocess.check_output([str(probe), str(fixture), str(plane), mode], text=True)
    return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(io.StringIO(out))]


def main(probe, fixture):
    for plane in (0, 1):
        idle = run(probe, fixture, plane, 'idle')
        jump = run(probe, fixture, plane, 'jump')
        assert idle[-1]['grounded'] == 1 and idle[-1]['landings'] == 1
        assert idle[-1]['x'] == idle[0]['x'] and idle[-1]['y'] >= idle[0]['y']
        assert jump[-1]['jumps'] == 1 and jump[-1]['landings'] == 2
        assert min(r['y'] for r in jump[40:]) < idle[-1]['y'] - 50
        assert jump[-1]['y'] == idle[-1]['y'] and jump[-1]['grounded'] == 1
        for mode, direction in [('left', -1), ('right', 1), ('right-jump', 1)]:
            rows = run(probe, fixture, plane, mode)
            assert rows[-1]['frame'] == 180
            assert (rows[-1]['x'] - rows[0]['x']) * direction > 100
            assert all(abs(r['vx']) <= 6 for r in rows)
            if mode == 'right-jump':
                assert rows[-1]['jumps'] == 1 and rows[-1]['landings'] >= 2
        print(f'Plane {plane}: idle, jump, left, right, right-jump OK')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('probe', type=Path)
    p.add_argument('fixture', type=Path)
    a = p.parse_args()
    main(a.probe.resolve(), a.fixture.resolve())
