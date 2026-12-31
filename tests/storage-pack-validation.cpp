#include "Storage.h"

#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using swm::Storage;
using Bytes = std::vector<unsigned char>;

namespace
{

void Require(bool condition, const char *description)
{
    if (!condition)
        throw std::runtime_error(description);
}

void Put32(Bytes &bytes, std::size_t pos, std::uint32_t value)
{
    for (unsigned int i = 0; i < 4; ++i)
        bytes.at(pos + i) = static_cast<unsigned char>(value >> (i * 8));
}

// Entirely synthetic archive, with one dummy entry and four arbitrary bytes.
Bytes Fixture()
{
    Bytes bytes(36, 0);
    const std::string magic = "RSDKv5";
    for (std::size_t i = 0; i < magic.size(); ++i)
        bytes[i] = static_cast<unsigned char>(magic[i]);
    bytes[6] = 1;
    Put32(bytes, 24, 32);
    Put32(bytes, 28, 4);
    bytes[32] = 0x42;
    return bytes;
}

void Write(const fs::path &path, const Bytes &bytes)
{
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    out.write(reinterpret_cast<const char *>(bytes.data()), bytes.size());
    Require(static_cast<bool>(out), "fixture write failed");
}

Bytes Read(const fs::path &path)
{
    std::ifstream in(path, std::ios::binary);
    return Bytes(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

struct Scratch {
    fs::path path;
    Scratch()
    {
        std::string pattern = (fs::temp_directory_path() / "swm-pack-test-XXXXXX").string();
        const char *dir = mkdtemp(&pattern[0]);
        Require(dir != nullptr, "mkdtemp failed");
        path = dir;
    }
    ~Scratch()
    {
        std::error_code ec;
        fs::remove_all(path, ec);
    }
};

} // namespace

int main()
{
    try {
        Scratch scratch;
        const fs::path probe = scratch.path / "probe.rsdk";
        const Bytes good = Fixture();
        const auto check = [&](Bytes bytes, bool headerValid, bool packValid) {
            Write(probe, bytes);
            Require(Storage::IsValidDataPackHeader(probe.string()) == headerValid, "unexpected header validation result");
            Require(Storage::IsValidDataPack(probe.string()) == packValid, "unexpected full validation result");
        };
        check(good, true, true);
        for (char version : std::string("34B5")) {
            Bytes data = good;
            data[5] = static_cast<unsigned char>(version);
            check(data, true, true);
        }
        check(Bytes{'R','S','D','K'}, false, false);
        Bytes bad = good;
        bad[5] = '9';
        check(bad, false, false);
        bad = good;
        bad[6] = 0;
        check(bad, false, false);
        bad = good;
        bad[6] = 2; // second table record missing
        check(bad, false, false);
        bad = good;
        bad.resize(31);
        check(bad, false, false);
        bad = good;
        bad.pop_back();
        check(bad, true, false);
        bad = good;
        Put32(bad, 24, 0xFFFFFFFFu);
        check(bad, true, false);
        bad = good;
        Put32(bad, 24, 8); // payload pointing into the file table
        check(bad, true, false);
        bad = good;
        Put32(bad, 28, 0x7FFFFFFFu);
        check(bad, true, false);
        bad = good;
        Put32(bad, 28, 0x80000004u); // encryption flag is not length
        check(bad, true, true);
        bad = good;
        Put32(bad, 24, 36);
        Put32(bad, 28, 0);
        check(bad, true, true);
        Require(!Storage::IsValidDataPack(scratch.path.string()), "directory accepted as archive");
        Require(!Storage::IsValidDataPack((scratch.path / "missing").string()), "missing file accepted");

        const fs::path usbRoot = scratch.path / "usb";
        const fs::path drive = usbRoot / "dev" / "part";
        const fs::path usbPack = Storage::UsbDataPackPath(drive.string());
        fs::create_directories(usbPack.parent_path());
        Require(setenv("SWM_USB_ROOT", usbRoot.c_str(), 1) == 0, "could not set stand-in drive root");
        const fs::path root = scratch.path / "data";
        fs::create_directories(root);
        Storage storage(root.string(), true);
        const fs::path installed = storage.PathFor(Storage::kDataPackName);
        const fs::path pending = storage.PendingDataPackPath();
        Write(installed, good);
        Write(usbPack, good);

        bad = good;
        bad.pop_back();
        Write(pending, bad);
        Require(storage.ApplyPendingFiles() == 0, "invalid staged pack was installed");
        Require(Read(installed) == good && Read(usbPack) == good, "existing packs were damaged");
        Require(!fs::exists(pending), "invalid staged pack was not discarded");

        Bytes replacement = good;
        replacement[32] = 0x55;
        Write(pending, replacement);
        Require(storage.ApplyPendingFiles() == 1, "valid staged pack was not installed");
        Require(Read(installed) == replacement, "installed content did not change");
        Require(!fs::exists(pending) && !fs::exists(usbPack), "redundant copies were not removed");
        std::cout << "Storage pack validation passed\n";
        return 0;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
