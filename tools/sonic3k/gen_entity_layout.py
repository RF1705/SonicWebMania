#!/usr/bin/env python3
"""Generate load/store adapters between the reconstructed cores' structs and an entity's memory.

The reconstructed cores (tools/sonic3k/*.hpp) each declare the fields they touch as a small struct,
with the original entity offset of every field in a trailing comment ("// +0x50"). The RSDKv5U entity
the engine allocates has the same layout as the original Sonic Origins entity (vtable pointer at +0,
position at +8, ...), so a core can run directly on an engine entity: copy its fields in from the
entity's bytes, run the core, copy them back. With 32-bit pointers (the TV) the engine's header is 4
bytes shorter, so its fields (+0x8..+0x5e in the original) sit 4 bytes lower: host() maps them.

This script reads the struct declarations and writes one header with, for every struct it can map,
    void load(Struct&, const std::uint8_t* entity)
    void store(const Struct&, std::uint8_t* entity)
Fields without an offset (context values, pointers, references to other structs that are not part of
the entity) are skipped and listed in a comment, so the glue code fills them itself.

Usage: gen_entity_layout.py OUT.hpp HEADER.hpp[:Namespace::Struct,...] ...
"""
import re
import sys

SIZES = {'std::int8_t': 1, 'std::uint8_t': 1, 'std::int16_t': 2, 'std::uint16_t': 2,
         'std::int32_t': 4, 'std::uint32_t': 4, 'std::int64_t': 8, 'std::uint64_t': 8, 'bool': 1,
         'StateSlot': 16}
FIELD = re.compile(r'^\s*((?:const\s+)?[\w:]+\*?)\s+([^;(]+);\s*(?://(.*))?$')
OFFSET = re.compile(r'\+0x([0-9a-fA-F]+)')


def parse(path):
    """Return {struct name: [(type, name, offset or None, comment)]} for the top-level structs."""
    structs, current, depth = {}, None, 0
    for line in open(path, encoding='utf-8'):
        code = line.split('//')[0]
        if current is None:
            m = re.match(r'^\s*struct\s+(\w+)\s*\{', code)
            if m and '}' not in code:
                current, depth = m.group(1), 1
                structs[current] = []
            continue
        depth += code.count('{') - code.count('}')
        if depth <= 0:
            current = None
            continue
        if depth != 1:
            continue
        m = FIELD.match(line.rstrip('\n'))
        if not m or '(' in code:
            continue
        ftype, names, comment = m.group(1), m.group(2), m.group(3) or ''
        names = [n.split('=')[0].strip() for n in names.split(',')]
        if any(not re.fullmatch(r'[\w\[\]]+', n) for n in names):
            continue
        # Only "// +0x.." itself: "// camera +0x60" is another entity's field, "// +0x130 non-null" a pointer test.
        in_entity = comment.lstrip().startswith('+0x') and 'non-null' not in comment.split('(')[0]
        offs = [int(x, 16) for x in OFFSET.findall(comment.split('(')[0])] if in_entity else []
        size = SIZES.get(ftype.replace('const ', ''))
        if offs and size and len(offs) < len(names):   # "a, b; // +0x10" or a "+0x10..+0x1b" range
            offs = [offs[0] + i * size for i in range(len(names))]
        for i, n in enumerate(names):
            structs[current].append((ftype, n, offs[i] if i < len(offs) and not ftype.endswith('*') else None,
                                     comment.strip()))
    return structs


def emit(out, ns, name, fields, structs, prefix='', skipped=None):
    lines = []
    for ftype, fname, off, _ in fields:
        base = ftype.replace('const ', '')
        if base in structs and off is None and not ftype.endswith('*'):   # a nested part of the same entity
            sub = emit(out, ns, base, structs[base], structs, prefix + fname + '.', skipped)
            lines += sub
            continue
        if off is None or '[' in fname or base not in SIZES:
            skipped.append(prefix + fname)
            continue
        lines.append((base, prefix + fname, off))
    return lines


def main():
    out_path = sys.argv[1]
    body = []
    includes = []
    structs = {}
    for arg in sys.argv[2:]:   # every struct of every header, so a nested part may come from another one
        structs.update(parse(arg.partition(':')[0]))
    for arg in sys.argv[2:]:
        path, _, wanted = arg.partition(':')
        includes.append(path.split('/')[-1])
        for qual in wanted.split(','):
            ns, _, name = qual.rpartition('::')
            skipped = []
            fields = emit(None, ns, name, structs[name], structs, '', skipped)
            ranges = sorted((off, off + SIZES[t], f) for t, f, off in fields)
            for (a0, a1, f0), (b0, b1, f1) in zip(ranges, ranges[1:]):
                if b0 < a1:
                    sys.exit(f'{qual}: {f0} and {f1} overlap')
            body.append(f'// {qual}: {len(fields)} fields at their entity offsets.')
            if skipped:
                body.append('// Not in the entity (filled by the caller): ' + ', '.join(skipped) + '.')
            body.append(f'inline void load({qual}& s, const std::uint8_t* e) {{')
            for t, f, off in fields:
                if t == 'StateSlot':
                    body.append(f'    detail::load_slot(s.{f}, e + host(0x{off:x}));')
                else:
                    body.append(f'    std::memcpy(&s.{f}, e + host(0x{off:x}), sizeof(s.{f}));')
            body.append('}')
            body.append(f'inline void store(const {qual}& s, std::uint8_t* e) {{')
            for t, f, off in fields:
                if t == 'StateSlot':
                    body.append(f'    detail::store_slot(s.{f}, e + host(0x{off:x}));')
                else:
                    body.append(f'    std::memcpy(e + host(0x{off:x}), &s.{f}, sizeof(s.{f}));')
            body.append('}')
            body.append('')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('#pragma once\n// Generated by tools/sonic3k/gen_entity_layout.py from the reconstructed cores. Do not edit.\n')
        f.write('// Copies the cores\' fields from and to an entity at their original offsets.\n')
        f.write('#include <cstddef>\n#include <cstdint>\n#include <cstring>\n')
        for inc in dict.fromkeys(includes):
            f.write(f'#include "{inc}"\n')
        f.write('\nnamespace s3k_layout {\n\n')
        f.write('/** How much shorter the engine\'s entity header is than the original\'s (4 with 32-bit pointers). */\n')
        f.write('constexpr std::size_t kHeaderShift = 8 - sizeof(void *);\n')
        f.write('/** Where the field at original offset @p off is in an engine entity: the header fields move with it. */\n')
        f.write('constexpr std::size_t host(std::size_t off) { return off >= 8 && off < 0x60 ? off - kHeaderShift : off; }\n\n')
        f.write('namespace detail {\n')
        f.write('// A 16-byte state slot: the callback (here the original RVA) at +0, the timer at +8, the priority at +0xf.\n')
        f.write('inline void load_slot(s3k_player::StateSlot& s, const std::uint8_t* p) {\n'
                '    std::memcpy(&s.callback, p, 8);\n    std::memcpy(&s.timer, p + 8, 4);\n    s.priority = p[0xf];\n}\n')
        f.write('inline void store_slot(const s3k_player::StateSlot& s, std::uint8_t* p) {\n'
                '    std::memcpy(p, &s.callback, 8);\n    std::memcpy(p + 8, &s.timer, 4);\n    p[0xf] = s.priority;\n}\n')
        f.write('} // namespace detail\n\n')
        f.write('\n'.join(body))
        f.write('\n} // namespace s3k_layout\n')


if __name__ == '__main__':
    main()
