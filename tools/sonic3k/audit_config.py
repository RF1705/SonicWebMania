#!/usr/bin/env python3
"""Compare a local pack's native config views to the static Windows registry."""
import argparse
from collections import Counter
import ctypes as ct
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from export_aiz import Pack, md5, words
from inspect_callbacks import inspect

ROOT = Path(__file__).resolve().parent
U8, Size = ct.c_uint8, ct.c_size_t


class Name(ct.Structure):
    _fields_ = [('data', ct.c_void_p), ('length', Size)]

    def text(self):
        return ct.string_at(self.data, self.length).decode('utf-8')


class Classes(ct.Structure):
    _fields_ = [('names', Name * 255), ('count', Size)]

    def values(self):
        return [self.names[i].text() for i in range(self.count)]


class Scene(ct.Structure):
    _fields_ = [('folder', Name), ('id', Name), ('filter', U8)]


class Group(ct.Structure):
    _fields_ = [('hash', U8 * 16), ('instances', ct.c_uint16)]


class Config:
    def __init__(self, directory):
        binary = Path(directory) / 'config.so'
        subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11',
                        '-Wall', '-Wextra', '-Werror', '-pedantic', '-fPIC', '-shared',
                        str(ROOT / 'native/config.c'), '-o', str(binary)], check=True)
        self.lib = ct.CDLL(str(binary.resolve()))
        self.lib.swm_game_config.argtypes = [ct.c_char_p, Size, ct.POINTER(Classes),
                                              ct.POINTER(Scene), Size, ct.POINTER(Size)]
        self.lib.swm_stage_classes.argtypes = [ct.c_char_p, Size, ct.POINTER(Classes),
                                                ct.POINTER(U8)]

        self.lib.swm_scene_groups.argtypes = [ct.c_char_p, Size, ct.POINTER(Group),
                                               Size, ct.POINTER(Size)]

    def groups(self, data):
        groups, count = (Group * 255)(), Size()
        if not self.lib.swm_scene_groups(data, len(data), groups, len(groups), count):
            raise ValueError('Invalid scene object table')
        return [(bytes(g.hash), g.instances) for g in groups[:count.value]]

    def game(self, data, capacity=4096):
        classes, count, scenes = Classes(), Size(), (Scene * capacity)()
        if not self.lib.swm_game_config(data, len(data), classes, scenes, capacity, count):
            raise ValueError('Invalid GameConfig scene list or scene capacity exceeded')
        return classes.values(), [(s.folder.text(), s.id.text(), s.filter)
                                  for s in scenes[:count.value]]

    def stage(self, data, globals_):
        classes, include = Classes(), U8()
        if not self.lib.swm_stage_classes(data, len(data), classes, include):
            raise ValueError('Invalid StageConfig class table')
        return (globals_ if include.value else []) + classes.values()


def audit(config, pack, registry):
    globals_, scenes = config.game(pack.read('Data/Game/GameConfig.bin'))
    required = set()
    folders = {}
    for folder, scene_id, _ in scenes:
        if folder in folders:
            folders[folder]['scenes'].append(scene_id)
            continue
        row = folders[folder] = {'scenes': [scene_id]}
        try:
            resource = pack.read('Data/Stages/' + folder + '/StageConfig.bin')
        except KeyError:
            row['error'] = 'missing StageConfig'
            continue
        names = config.stage(resource, globals_)
        required.update(names)
        row.update(slots=len(names), unmatched=sorted(set(names) - registry),
                   duplicates=sorted(k for k, n in Counter(names).items() if n > 1))
    parsed = 0
    for folder, row in folders.items():
        if 'error' in row:
            continue
        keys = {key: name for name in row['unmatched'] for key in (md5(name), words(md5(name)))}
        row['placements'] = {}
        for scene_id in row['scenes']:
            path = f'Data/Stages/{folder}/Scene{scene_id}.bin'
            try:
                scene = pack.read(path)
            except KeyError:
                row['placements'][scene_id] = None
                continue
            parsed += 1
            counts = Counter()
            for key, n in config.groups(scene):
                if key in keys:
                    counts[keys[key]] += n
            row['placements'][scene_id] = dict(counts)
    return dict(scenes=len(scenes), parsed_scenes=parsed, global_slots=len(globals_), registry=len(registry),
                unique_required=len(required), matched=len(required & registry),
                unmatched=sorted(required - registry), folders=folders)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('exe', type=Path)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--strict', action='store_true', help='fail on missing configs or unmatched names')
    args = parser.parse_args()
    registry = {record['name'] for record in inspect(args.exe)}
    with tempfile.TemporaryDirectory() as temp:
        result = audit(Config(temp), Pack(args.pack), registry)
    folders = result['folders']
    missing = [k for k, v in folders.items() if 'error' in v]
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['parsed_scenes']}/{result['scenes']} scene entries, "
              f"{len(folders) - len(missing)}/{len(folders)} stage configs")
        print(f"{result['matched']}/{result['unique_required']} unique names found in "
              f"{result['registry']} Windows registrations. No gameplay coverage implied.")
        for folder, row in folders.items():
            if 'error' in row:
                print(folder, row['error'])
            elif row['unmatched'] or row['duplicates']:
                print(folder, 'unmatched:', row['unmatched'], 'duplicates:', row['duplicates'],
                      'placements:', row.get('placements', {}))
    if args.strict and (missing or result['unmatched'] or result['parsed_scenes'] != result['scenes']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
