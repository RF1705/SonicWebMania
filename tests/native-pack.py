"""Run without arguments for CI or supply a local Sonic3ku.rsdk for a read-only check."""
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / 'src/port'


def string(value):
    return bytes([len(value)]) + value


def fixture(folder=b'3K_AIZ1', duplicate=None):
    # Minimal metadata only. The sample contains no real scene or artwork.
    cfg = (b'CFG\0' + bytes(3 + 3 + 1 + 16 + 1) + struct.pack('<HB', 1, 1)
           + string(b'Test') + bytes([1]) + string(b'Example') + string(folder)
           + string(b'1') + bytes([0]))
    items = [('Data/Game/GameConfig.bin', cfg),
             ('Data/Stages/3K_AIZ1/StageConfig.bin', bytes(6)),
             ('Data/Stages/3K_AIZ1/Scene1.bin', bytes(24))]
    if duplicate is not None:
        items.append(items[duplicate])
    header = b'RSDKv5' + struct.pack('<H', len(items))
    offset = 8 + len(items) * 24
    for name, data in items:
        digest = hashlib.md5(name.lower().encode()).digest()
        key = b''.join(digest[i:i+4][::-1] for i in range(0, 16, 4))
        header += key + struct.pack('<II', offset, len(data))
        offset += len(data)
    return header + b''.join(data for _, data in items)


harness = r"""
#include "RetroGames.h"
#include "Storage.h"
#include "RsdkPack.h"
#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>

namespace fs = std::filesystem;
using namespace swm;
int main(int argc, char **argv)
{
    assert(argc == 2);
    const fs::path data("profile");
    const fs::path drive("usb/device/partition");
    fs::create_directories(data / "retro");
    fs::create_directories(drive / "SonicWebMania/retro");
    assert(setenv("SWM_USB_ROOT", "usb", 1) == 0);
    Storage storage(data.string(), true);
    RetroLibrary library(storage);
    const auto *info = RetroLibrary::FindGame("sonic3k");
    assert(info && info->nativeV5 && info->Supports(RetroEdition::Origins));
    assert(!info->Supports(RetroEdition::Classic));
    auto file = RetroLibrary::PackFileName(info->id, RetroEdition::Origins);
    auto tv = data / "retro" / file;
    auto usb = drive / "SonicWebMania/retro" / file;
    assert(!library.AnyPlayable() && library.NativePackState() == PackState::Missing);
    assert(RsdkPack::IsSonic3kPack(argv[1]));
    assert(!RsdkPack::IsSonic3kPack("wrong"));
    assert(!RsdkPack::IsSonic3kPack("truncated"));
    for (const char *bad : {"duplicate-config", "duplicate-stage", "duplicate-scene",
                            "short-table", "header-offset", "outside-file", "overflow-offset"}) {
        assert(!RsdkPack::IsSonic3kPack(bad));
        assert(RetroLibrary::Inspect(bad, nullptr, true) == PackState::Invalid);
    }
    assert(RetroLibrary::Inspect(argv[1], nullptr) == PackState::Invalid);
    fs::copy_file(argv[1], usb);
    auto games = library.Scan();
    bool found = false;
    for (const auto &g : games) {
        if (!g.info.nativeV5) continue;
        found = true;
        assert(g.origins.onUsb && g.origins.version == '5');
        assert(g.origins.state == PackState::Ready && !g.origins.standalone);
        assert(!g.Playable() && g.classic.state == PackState::Missing);
    }
    assert(found && library.NativePackState() == PackState::Ready);
    assert(!storage.HasValidDataPack() && !library.AnyPlayable());
    fs::copy_file("truncated", tv.string() + ".pending");
    assert(library.ApplyPendingPacks() == 0 && fs::exists(usb) && !fs::exists(tv));
    fs::copy_file("duplicate-stage", tv.string() + ".pending");
    assert(library.ApplyPendingPacks() == 0 && fs::exists(usb) && !fs::exists(tv));
    fs::copy_file(argv[1], tv.string() + ".pending");
    assert(library.ApplyPendingPacks() == 1 && !fs::exists(usb) && fs::exists(tv));
    assert(!library.AnyPlayable() && library.NativePackState() == PackState::Ready);
    std::ofstream(data / "retro/sonic2-origins.rsdk") << "RSDKv4" << std::string(80, 'x');
    auto playable = library.ScanPlayable();
    assert(playable.size() == 1 && std::string(playable.front().info.id) == "sonic2");
    assert(!fs::exists(data / "Data.rsdk"));
}
"""

with tempfile.TemporaryDirectory() as working:
    tmp = Path(working)
    (tmp / 'sample').write_bytes(fixture())
    (tmp / 'wrong').write_bytes(fixture(b'Other'))
    (tmp / 'truncated').write_bytes(fixture()[:-1])
    for index, name in enumerate(('duplicate-config', 'duplicate-stage', 'duplicate-scene')):
        (tmp / name).write_bytes(fixture(duplicate=index))
    (tmp / 'short-table').write_bytes(fixture()[:79])
    for name, offset in (('header-offset', 8), ('outside-file', len(fixture())),
                         ('overflow-offset', 0xFFFFFFFF)):
        malformed = bytearray(fixture())
        struct.pack_into('<I', malformed, 8 + 16, offset)
        (tmp / name).write_bytes(malformed)
    (tmp / 'test.cpp').write_text(harness)
    flags = ['-Wall', '-Wextra', '-Werror', '-DSWM_TARGET_WEBOS=1']
    subprocess.run(['cc', '-std=c11', *flags, '-c', src / 'v5/config.c', '-o', 'config.o'],
                   cwd=tmp, check=True)
    subprocess.run(['c++', '-std=c++17', *flags, '-I', src, 'test.cpp', 'config.o',
                    *(src / (name + '.cpp') for name in ('RetroGames', 'Storage', 'UsbDrives', 'RsdkPack', 'Md5')),
                    '-o', 'test'], cwd=tmp, check=True)
    sample = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else tmp / 'sample'
    subprocess.run([tmp / 'test', sample], cwd=tmp, check=True)
    print('Native pack checks passed:', sample.name)
