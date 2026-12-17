#!/usr/bin/env python3
"""Build and run the local Sonic 3K preview regressions without uploading assets."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(*args):
    command = [str(x) for x in args]
    print('+', shlex.join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def test(name, *args):
    run(sys.executable, ROOT / ('test_' + name + '.py'), *args)


def main(pack, suite, compiler, route):
    if suite != 'synthetic':
        if pack is None or not pack.is_file():
            raise ValueError('Provide the path to your local Sonic3ku.rsdk')
        pack = pack.resolve()
    test('mgz_quake')
    test('mgz_events')
    test('mgz_enemies')
    test('mgz_tunnelbot')
    test('mgz_transition')
    test('mgz_flight')
    test('mgz_rescue')
    test('mgz_results')
    test('cnz_barrels')
    test('cnz_bounce')
    test('cnz_cannon')
    test('cnz_orbits')
    test('cnz_lighting')
    test('cnz_enemies')
    test('cnz_bowling')
    test('cnz_transition')
    test('cnz_gravitron')
    test('cnz_clear')
    test('icz_snowboard')
    test('icz_ice')
    test('icz_blocks')
    test('icz_icicles')
    test('icz_platforms')
    test('icz_weather')
    test('icz_enemies')
    test('icz_icedus')
    test('icz_freeze')
    test('icz_transition')
    test('icz_froster')
    test('icz_clear')
    test('lbz_security')
    test('lbz_cylinders')
    test('lbz_elevators')
    test('lbz_spikes')
    test('lbz_enemies')
    test('lbz_twin_hammer')
    test('lbz_transition')
    test('lbz_water')
    test('lbz_platforms')
    test('lbz_ball_shooter')
    test('lbz_cannon_logic')
    test('lbz_original')
    test('lbz_mhz_handoff')
    test('mhz_mushrooms')
    test('mhz_platshrooms')
    test('mhz_fungipults')
    test('mhz_parashrooms')
    test('mhz_pathinverters')
    test('mhz_uncurlplants')
    test('mhz_vinetraps')
    test('mhz_flingramps')
    if suite != 'synthetic':
        test('cnz_water', pack)
        test('lbz_original', pack)
        test('lbz_mhz_handoff', pack)
        test('mhz_mushrooms', pack)
        test('mhz_platshrooms', pack)
        test('mhz_fungipults', pack)
        test('mhz_parashrooms', pack)
        test('mhz_pathinverters', pack)
        test('mhz_uncurlplants', pack)
        test('mhz_vinetraps', pack)
        test('mhz_flingramps', pack)
    if suite == 'objects':
        test('meramora', pack)
        test('object_integration', pack)
        test('extra_spikes', pack)
        test('flamemobile', pack)
        test('boss_bridge', pack)
        test('hydrocity', pack)
        test('water', pack)
        test('stage_palette', pack)
        test('hcz_current', pack)
        test('hcz_enemies', pack)
        test('hcz_extra_enemies', pack)
        test('bigshaker', pack)
        test('hcz_stage', pack)
        test('hcz2_hazards', pack)
        test('screw_mobile', pack)
        test('hcz_clear', pack)
        test('mgz_wrap', pack)
        test('mgz_wheels', pack)
        return
    with tempfile.TemporaryDirectory(prefix='sonic3k-tests-') as tmp:
        build = Path(tmp)
        names = ('geometry_probe', 'surface_probe', 'movement_probe')
        for name in names:
            run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / (name + '.cpp'), '-o', build / name)
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_bridge_platform.cpp', '-o', build / 'test_bridge_platform')
        run(build / 'test_bridge_platform')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_water_physics.cpp', '-o', build / 'test_water_physics')
        run(build / 'test_water_physics')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_beam_logic.cpp', '-o', build / 'test_lbz_beam_logic')
        run(build / 'test_lbz_beam_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_beam_collision.cpp', '-o', build / 'test_lbz_beam_collision')
        run(build / 'test_lbz_beam_collision')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_big_arm_logic.cpp', '-o', build / 'test_lbz_big_arm_logic')
        run(build / 'test_lbz_big_arm_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_big_arm_grab.cpp', '-o', build / 'test_lbz_big_arm_grab')
        run(build / 'test_lbz_big_arm_grab')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_big_arm_drop.cpp', '-o', build / 'test_lbz_big_arm_drop')
        run(build / 'test_lbz_big_arm_drop')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_big_arm_defeat.cpp', '-o', build / 'test_lbz_big_arm_defeat')
        run(build / 'test_lbz_big_arm_defeat')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_big_arm_ending.cpp', '-o', build / 'test_lbz_big_arm_ending')
        run(build / 'test_lbz_big_arm_ending')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_lbz_big_arm_escape.cpp', '-o', build / 'test_lbz_big_arm_escape')
        run(build / 'test_lbz_big_arm_escape')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_mushroom_logic.cpp', '-o', build / 'test_mhz_mushroom_logic')
        run(build / 'test_mhz_mushroom_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_platshroom_logic.cpp', '-o', build / 'test_mhz_platshroom_logic')
        run(build / 'test_mhz_platshroom_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_fungipult_logic.cpp', '-o', build / 'test_mhz_fungipult_logic')
        run(build / 'test_mhz_fungipult_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_parashroom_logic.cpp', '-o', build / 'test_mhz_parashroom_logic')
        run(build / 'test_mhz_parashroom_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_pathinverter_logic.cpp', '-o', build / 'test_mhz_pathinverter_logic')
        run(build / 'test_mhz_pathinverter_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_uncurlplant_logic.cpp', '-o', build / 'test_mhz_uncurlplant_logic')
        run(build / 'test_mhz_uncurlplant_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_vinetrap_logic.cpp', '-o', build / 'test_mhz_vinetrap_logic')
        run(build / 'test_mhz_vinetrap_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_mhz_flingramp_logic.cpp', '-o', build / 'test_mhz_flingramp_logic')
        run(build / 'test_mhz_flingramp_logic')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_current_transport.cpp', '-o', build / 'test_current_transport')
        run(build / 'test_current_transport')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_moving_wall.cpp', '-o', build / 'test_moving_wall')
        run(build / 'test_moving_wall')
        run(*shlex.split(compiler), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O2', ROOT / 'test_vertical_wrap.cpp', '-o', build / 'test_vertical_wrap')
        run(build / 'test_vertical_wrap')
        test('geometry_probe', build / 'geometry_probe')
        test('surface_probe', build / 'surface_probe')
        probe = build / 'movement_probe'
        test('bridge_native', probe)
        test('current_native', probe)
        test('moving_wall_native', probe)
        test('vertical_wrap_native', probe)
        test('wheel_native', probe)
        test('cnz_floor_native', probe)
        test('icz_blocks_native', probe)
        test('icz_platforms_native', probe)
        test('lbz_cylinders_native', probe)
        test('lbz_elevators_native', probe)
        if suite == 'synthetic':
            return
        fixture = build / 'aiz1.geo'
        run(sys.executable, ROOT / 'export_aiz.py', pack, fixture)
        test('movement_probe', probe, fixture)
        test('vertical_wrap_native', probe, pack)
        test('moving_wall_geometry', build / 'test_moving_wall', pack)
        test('current_geometry', build / 'test_current_transport', pack)
        test('surface_probe', build / 'surface_probe', '--real', fixture)
        test('hydrocity', pack, '--geometry-probe', build / 'geometry_probe')
        for name in ('sprite_animation', 'enemies', 'meramora', 'object_integration', 'extra_spikes', 'flamemobile', 'boss_bridge', 'water', 'stage_palette', 'hcz_current', 'hcz_enemies', 'hcz_extra_enemies', 'bigshaker', 'hcz_stage', 'hcz2_hazards', 'screw_mobile', 'hcz_clear', 'mgz_wrap', 'mgz_wheels', 'animated_tiles'):
            test(name, pack)
        for name in ('interactions', 'objects', 'springs', 'platforms', 'plane_switches', 'slopes', 'real_loops', 'integrated_loops', 'checkpoints', 'collapses', 'walls', 'ropes', 'zip_rope', 'waterfall_log', 'firebreath', 'act2_objects', 'act2_collapses'):
            test(name, probe, pack)
        if route:
            test('full_route', probe, pack, '--spring-corridor')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', nargs='?', type=Path)
    parser.add_argument('--suite', choices=('synthetic', 'objects', 'full'), default='full')
    parser.add_argument('--compiler', default=os.environ.get('CXX', 'c++'))
    parser.add_argument('--route', action='store_true', help='Also run the original-spawn route through FireBreath and the spring corridor')
    args = parser.parse_args()
    if args.route and args.suite != 'full':
        parser.error('--route requires --suite full')
    if args.suite != 'synthetic' and (args.pack is None or not args.pack.is_file()):
        parser.error('provide your local Sonic3ku.rsdk path')
    main(args.pack, args.suite, args.compiler, args.route)
    print('Selected regression suite passed.')
