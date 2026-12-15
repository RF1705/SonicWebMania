#!/usr/bin/env python3
"""Read-only inventory of object callback registration in Sonic Origins x64.

This is a build-specific research utility, not a game implementation.
Requires GNU objdump. It does not execute or patch the input PE.
The layout is derived from the observed LinkGameLogic routine at RVA
0xad750 and the public RSDKv5U RegisterObject API.
"""
import argparse
import json
import re
import struct
import subprocess
from pathlib import Path

BASE = 0x140000000
SLOTS = dict(zip(range(0x10, 0x60, 8), (
    'update', 'late_update', 'static_update', 'draw', 'create',
    'stage_load', 'editor_load', 'editor_draw', 'serialize', 'static_load')))


def inspect(path):
    with path.open('rb') as f:
        f.seek(0x3c)
        pe, = struct.unpack('<I', f.read(4))
        f.seek(pe)
        if f.read(4) != b'PE\0\0':
            raise ValueError('Not PE')
        machine, count, _, _, _, opt_size, _ = struct.unpack('<HHIIIHH', f.read(20))
        if machine != 0x8664:
            raise ValueError('Expected x64 PE')
        opt = f.read(opt_size)
        if opt[:2] != b'\x0b\x02' or struct.unpack_from('<Q', opt, 24)[0] != BASE:
            raise ValueError('Unexpected PE format or image base')
        sections = {}
        for _ in range(count):
            hdr = f.read(40)
            name = hdr[:8].rstrip(b'\0').decode('ascii')
            _, rva, size, offset = struct.unpack_from('<IIII', hdr, 8)
            sections[name] = (rva, size, offset)
        def read_section(name):
            rva, size, offset = sections[name]
            f.seek(offset)
            return rva, f.read(size)
        code_rva, code = read_section('.didata')
        data_rva, data = read_section('.shared')
    records = []
    for match in re.finditer(rb'\x8b\x15....\x81\xfa\x00\x04\x00\x00', code, re.S):
        pos = match.start()
        rva = code_rva + pos
        counter = rva + 6 + struct.unpack_from('<i', code, pos+2)[0]
        if counter != 0x28bdc78:
            continue
        chunk = code[pos:pos+512]
        name_ref = re.search(rb'\x48\x8d\x05(....)(?:(?!\x48\x8d\x05).){0,45}\x48\x89\x01', chunk, re.S)
        if not name_ref:
            continue
        name_rva = rva + name_ref.start() + 7 + struct.unpack('<i', name_ref.group(1))[0]
        off = name_rva - data_rva
        if not 0 <= off < len(data):
            continue
        name = data[off:off+100].split(b'\0')[0]
        if not re.fullmatch(rb'[A-Za-z0-9_:]+', name):
            continue
        sizes = re.search(rb'\xc7\x41\x68(....)\xc7\x41\x6c(....)', chunk, re.S)
        if not sizes:
            continue
        entity_size, static_size = struct.unpack('<II', sizes.group(1)+sizes.group(2))
        records.append(dict(name=name.decode(), registration_rva=hex(rva),
                            entity_size_x64=entity_size, static_size_x64=static_size))
    if not records or len({r['name'] for r in records}) != len(records):
        raise ValueError('Unsupported build or ambiguous registry pattern')
    return records


def disassemble(exe, start, end):
    out = subprocess.check_output([
        'objdump', '-d', '-j', '.didata', '--no-show-raw-insn', '-M', 'intel',
        f'--start-address={BASE+start:#x}', f'--stop-address={BASE+end:#x}', str(exe)
    ], text=True)
    rows = []
    for line in out.splitlines():
        m = re.match(r'^\s*([0-9a-f]+):\s+(\S+)\s*(.*?)\s*$', line)
        if m:
            addr, op, args = m.groups()
            args, _, comment = args.partition('#')
            rows.append((int(addr, 16)-BASE, op, args.replace(' ', '').strip(), comment.strip()))
    return rows


def decode_registration(rows):
    regs = {'rdx': None}
    slots = {}
    zero = None
    active = False
    for addr, op, args, comment in rows:
        if op == 'ret':
            break
        if not active:
            if op == 'mov' and args.startswith('DWORDPTR[rip') and args.endswith(',edx') and comment.startswith('0x1428bdc78'):
                active = True
            continue
        if op == 'xor' and args in ('edx,edx', 'eax,eax'):
            regs[{'edx,edx':'rdx','eax,eax':'rax'}[args]] = 0
            zero = True
            continue
        if op == 'lea' and comment.startswith('0x'):
            dst = args.split(',')[0]
            regs[dst] = int(comment.split()[0],16)-BASE
        elif op == 'cmp':
            a,b = args.split(',')
            if a not in regs or b not in regs:
                raise ValueError(f'unknown cmp {addr:x}: {args}')
            zero = regs[a] == regs[b]
        elif op in ('cmove','cmovne'):
            a,b = args.split(',')
            if zero is None or a not in regs or b not in regs:
                raise ValueError(f'unknown cmov {addr:x}')
            if zero == (op == 'cmove'):
                regs[a] = regs[b]
        elif op == 'mov':
            m = re.fullmatch(r'QWORDPTR\[rcx\+0x([0-9a-f]+)\],(\w+)', args)
            if m:
                off,src = int(m[1],16),m[2]
                if off in SLOTS or off == 0x60:
                    if src not in regs or off in slots:
                        raise ValueError(f'unknown/repeated slot {addr:x}')
                    slots[off] = regs[src]
            elif args.startswith('QWORDPTR[rcx],') or args.startswith('DWORDPTR[rcx+') or args.startswith('QWORDPTR[rip'):
                pass
            else:
                raise ValueError(f'unsupported mov {addr:x}: {args}')
        else:
            raise ValueError(f'unsupported instruction {addr:x}: {op} {args}')
    if set(slots) != set(SLOTS)|{0x60}:
        raise ValueError(f'incomplete slots: {slots}')
    if any(v is None or (v != 0 and not 0x1000 <= v < 0xaa4200)
           for k,v in slots.items() if k != 0x60):
        raise ValueError('callback outside inspected code section')
    return {name: hex(slots[k]) if slots[k] else None for k,name in SLOTS.items()}, hex(slots[0x60])


def analyze(exe):
    registry = inspect(exe)
    entries = [int(x['registration_rva'],16) for x in registry]
    lines = disassemble(exe, min(entries), max(entries)+512)
    starts = {addr:i for i,(addr,*_) in enumerate(lines)}
    failures = []
    for record,start in zip(registry,entries):
        try:
            callbacks,static_ptr = decode_registration(lines[starts[start]:starts[start]+120])
            record.update(callbacks=callbacks, static_pointer_rva=static_ptr)
        except (ValueError, KeyError) as e:
            failures.append({'name':record['name'], 'error':str(e)})
    return dict(records=registry,failures=failures)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('-o','--output',type=Path)
    a = p.parse_args()
    result = analyze(a.exe)
    s = json.dumps(result,indent=2)+'\n'
    if a.output:
        a.output.write_text(s,encoding='utf-8')
    else:
        print(s,end='')
    if result['failures']:
        raise SystemExit(1)
