#!/usr/bin/env bash
# Host-side smoke test for the webOS storage selection logic; no SDL or SDK needed.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
export HOME="$temp/home"
mkdir -p "$HOME"
unset SWM_DATA_DIR
cat > "$temp/test.cpp" <<'CPP'
#include "Storage.h"
#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>

int main()
{
    using swm::Storage;
    const auto home = std::filesystem::path(std::getenv("HOME"));
    const auto preference = home / ".sonicwebmania-network-storage";
    assert(Storage::NetworkStorageSelection().empty());
    assert(Storage::Resolve().Root() == (home / "data").string());
    assert(!Storage::Resolve().IsNetworkStorage());
    assert(!Storage::SetNetworkStorageSelection("../invalid"));
    assert(Storage::NetworkStorageSelection().empty());
    // Simulate the remembered choice of a share that is no longer mounted.
    std::ofstream(preference) << "../invalid\n";
    assert(Storage::Resolve().Root().empty());
    assert(Storage::SetNetworkStorageSelection(""));
    assert(Storage::NetworkStorageSelection().empty());
    assert(Storage::Resolve().Root() == (home / "data").string());
}
CPP
"${CXX:-c++}" -std=c++17 -DSWM_TARGET_WEBOS=1 -I"$root/src/port" \
    "$temp/test.cpp" "$root/src/port/Storage.cpp" "$root/src/port/UsbDrives.cpp" -o "$temp/test"
"$temp/test"
echo "Network storage smoke test passed."
