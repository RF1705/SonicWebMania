/**
 * @file Storage.cpp
 * @brief Implementation of the data directory helpers (see Storage.h).
 */
#include "Storage.h"

#include "UsbDrives.h"

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <system_error>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>

namespace fs = std::filesystem;

namespace swm
{
namespace
{

/** Name of the sub-directory used inside the app's home directory. */
constexpr const char *kDataFolderName = "data";
/** Fallback used when the home directory cannot be written (not persistent). */
constexpr const char *kVolatileFallback = "/tmp/sonicwebmania";
/** The engine's log file name (written by RSDK when logging is compiled in). */
constexpr const char *kEngineLogName = "log.txt";
/** Suffix of a Data.rsdk staged during play. */
constexpr const char *kPendingSuffix = ".pending";

// A hashed RSDK header has six signature bytes and a little-endian file count.
// Each table record is a 16-byte key followed by an offset and a length.
constexpr std::uint64_t kPackHeaderBytes = 8;
constexpr std::uint64_t kPackEntryBytes = 24;

std::uint32_t ReadLe32(const unsigned char *p)
{
    return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8)
           | (static_cast<std::uint32_t>(p[2]) << 16) | (static_cast<std::uint32_t>(p[3]) << 24);
}

bool ValidatePack(const std::string &path, bool checkEntries)
{
    std::error_code ec;
    if (!fs::is_regular_file(path, ec))
        return false;
    std::ifstream in(path, std::ios::binary);
    std::array<unsigned char, kPackHeaderBytes> header{};
    if (!in.read(reinterpret_cast<char *>(header.data()), header.size()))
        return false;
    if (header[0] != 'R' || header[1] != 'S' || header[2] != 'D' || header[3] != 'K' || header[4] != 'v'
        || (header[5] != '3' && header[5] != '4' && header[5] != '5' && header[5] != 'B'))
        return false;

    const std::uint64_t count = header[6] | (static_cast<unsigned int>(header[7]) << 8);
    if (!count)
        return false;
    const std::uint64_t tableEnd = kPackHeaderBytes + count * kPackEntryBytes;
    in.seekg(0, std::ios::end);
    const std::streamoff end = in.tellg();
    if (end < 0 || static_cast<std::uint64_t>(end) < tableEnd)
        return false;
    if (!checkEntries)
        return true;

    const std::uint64_t fileSize = static_cast<std::uint64_t>(end);
    in.seekg(kPackHeaderBytes, std::ios::beg);
    std::array<unsigned char, kPackEntryBytes> entry{};
    for (std::uint64_t i = 0; i < count; ++i) {
        if (!in.read(reinterpret_cast<char *>(entry.data()), entry.size()))
            return false;
        const std::uint64_t offset = ReadLe32(entry.data() + 16);
        const std::uint64_t size = ReadLe32(entry.data() + 20) & 0x7FFFFFFFu; // top bit is encryption flag
        if (offset > fileSize || size > fileSize - offset || (size != 0 && offset < tableEnd))
            return false;
    }
    return true;
}

/** Creates @p dir (and parents) and checks that a file can be written in it. */
bool EnsureWritableDirectory(const fs::path &dir)
{
    std::error_code ec;
    fs::create_directories(dir, ec);
    if (ec && !fs::is_directory(dir))
        return false;

    const fs::path probe = dir / ".write-test";
    {
        std::ofstream out(probe, std::ios::binary | std::ios::trunc);
        if (!out)
            return false;
    }
    fs::remove(probe, ec);
    return true;
}

// Network Storage mounts are exposed into the application jail by its root helper.
constexpr const char *kNetworkRoot = "/media/developer/network-storage";

bool SafeMountName(const std::string &name)
{
    return !name.empty() && name.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") == std::string::npos;
}

fs::path NetworkPreferencePath()
{
#if defined(SWM_TARGET_WEBOS)
    if (const char *home = std::getenv("HOME"))
        if (*home)
            return fs::path(home) / ".sonicwebmania-network-storage";
#endif
    return {};
}

// Same mount test as webos-network-storage: a leftover, unmounted directory
// has the same device number as its parent. Do not write into such directories.
bool MountedNetworkShare(const std::string &name, bool requireWritable)
{
    if (!SafeMountName(name))
        return false;
    const auto path = fs::path(kNetworkRoot) / name;
    struct stat parent {}, share {};
    if (stat(kNetworkRoot, &parent) != 0 || lstat(path.c_str(), &share) != 0
        || !S_ISDIR(share.st_mode) || share.st_dev == parent.st_dev)
        return false;
    if (!requireWritable)
        return true;
    struct statvfs info {};
    if (statvfs(path.c_str(), &info) != 0 || (info.f_flag & ST_RDONLY))
        return false;
    const auto folder = path / Storage::kUsbFolderName;
    struct stat data {};
    if (lstat(folder.c_str(), &data) == 0)
        return S_ISDIR(data.st_mode) && data.st_dev == share.st_dev && access(folder.c_str(), W_OK | X_OK) == 0;
    return access(path.c_str(), W_OK | X_OK) == 0;
}

bool PrepareNetworkDirectory(const std::string &name)
{
    if (!MountedNetworkShare(name, true))
        return false;
    const auto path = fs::path(kNetworkRoot) / name / Storage::kUsbFolderName;
    std::error_code ec;
    fs::create_directory(path, ec);
    if (ec || !MountedNetworkShare(name, true))
        return false;
    // Use an exclusive, uniquely named probe instead of overwriting a file on the NAS.
    std::string probe = (path / ".swm-write-XXXXXX").string();
    const int fd = mkstemp(probe.data());
    if (fd < 0)
        return false;
    const bool closed = close(fd) == 0;
    const bool removed = unlink(probe.c_str()) == 0;
    return closed && removed && MountedNetworkShare(name, true);
}

/** Last write time of @p path as seconds since the Unix epoch (0 on error). */
std::int64_t ModificationTime(const fs::path &path)
{
    std::error_code ec;
    const fs::file_time_type time = fs::last_write_time(path, ec);
    if (ec)
        return 0;

    // file_clock has no portable epoch in C++17; convert through the clocks' "now".
    const auto systemTime = std::chrono::time_point_cast<std::chrono::system_clock::duration>(
        time - fs::file_time_type::clock::now() + std::chrono::system_clock::now());
    return std::chrono::duration_cast<std::chrono::seconds>(systemTime.time_since_epoch()).count();
}


/**
 * The app's ID until 3.4.1: the Homebrew Channel asks for IDs under a domain
 * the author owns, so it became io.github.pustal.sonicwebmania. The TV treats that as another app,
 * with its own folder, so AdoptLegacyData() hands the old app's data over.
 */
constexpr const char *kLegacyAppId = "org.sonicwebmania.app";

/**
 * When @p dir (the data folder, $HOME/data) does not exist yet and the app
 * installed under its old ID (kLegacyAppId, a sibling of @p home) has one,
 * moves it here: a rename on the same storage, so nothing is copied and no
 * space is needed. Does nothing when the TV does not let the app see the
 * other app's folder.
 */
void AdoptLegacyData(const fs::path &home, const fs::path &dir)
{
    std::error_code ec;
    if (fs::exists(dir, ec))
        return;
    const fs::path legacy = home.parent_path() / kLegacyAppId / dir.filename();
    if (!fs::is_directory(legacy, ec))
        return;
    fs::rename(legacy, dir, ec);
    if (ec)
        std::fprintf(stderr, "[Storage] Could not move %s to %s (%s)\n", legacy.c_str(), dir.c_str(), ec.message().c_str());
    else
        std::fprintf(stderr, "[Storage] Moved %s to %s\n", legacy.c_str(), dir.c_str());
}

} // namespace

std::string Storage::NetworkStorageSelection()
{
    const auto path = NetworkPreferencePath();
    if (path.empty())
        return {};
    std::ifstream in(path);
    std::string name;
    if (std::getline(in, name))
        return name; // Invalid nonempty selections also fail closed at startup.
    return {};
}

std::vector<std::string> Storage::NetworkStorageMounts()
{
    std::vector<std::string> names;
#if defined(SWM_TARGET_WEBOS)
    if (NetworkPreferencePath().empty())
        return names;
    std::error_code ec;
    for (fs::directory_iterator it(kNetworkRoot, ec), end; !ec && it != end; it.increment(ec)) {
        const auto name = it->path().filename().string();
        if (MountedNetworkShare(name, true))
            names.push_back(name);
    }
    std::sort(names.begin(), names.end());
#endif
    return names;
}

bool Storage::SetNetworkStorageSelection(const std::string &name)
{
    const auto path = NetworkPreferencePath();
    if (path.empty() || (!name.empty() && !PrepareNetworkDirectory(name)))
        return false;
    // The preference must stay local so an offline NAS cannot hide it.
    std::string temp = path.string() + ".XXXXXX";
    const int fd = mkstemp(temp.data());
    if (fd < 0)
        return false;
    const std::string value = name + "\n";
    const bool written = write(fd, value.data(), value.size()) == static_cast<ssize_t>(value.size());
    const bool synced = fsync(fd) == 0;
    const bool closed = close(fd) == 0;
    if (written && synced && closed && rename(temp.c_str(), path.c_str()) == 0)
        return true;
    unlink(temp.c_str());
    return false;
}

bool Storage::IsNetworkStorage() const
{
    return root_.rfind(std::string(kNetworkRoot) + "/", 0) == 0;
}

Storage Storage::Resolve()
{
    if (const char *overrideDir = std::getenv("SWM_DATA_DIR")) {
        if (*overrideDir && EnsureWritableDirectory(overrideDir))
            return Storage(overrideDir, true);
    }

    const std::string network = NetworkStorageSelection();
    if (!network.empty()) {
        if (PrepareNetworkDirectory(network))
            return Storage((fs::path(kNetworkRoot) / network / kUsbFolderName).string(), true);
        // Never silently start a different save profile on an unavailable NAS.
        return Storage("", false);
    }

    if (const char *home = std::getenv("HOME")) {
        // On webOS HOME points at the app's private, persistent data folder.
        // On a desktop build it is the user's home, so use a dedicated sub-folder.
#if defined(SWM_TARGET_WEBOS)
        const fs::path dir = fs::path(home) / kDataFolderName;
        AdoptLegacyData(home, dir);
#else
        const fs::path dir = fs::path(home) / ".local" / "share" / "SonicWebMania";
#endif
        if (EnsureWritableDirectory(dir))
            return Storage(dir.string(), true);
    }

    EnsureWritableDirectory(kVolatileFallback);
    return Storage(kVolatileFallback, false);
}

Storage::Storage(std::string root, bool persistent) : root_(std::move(root)), persistent_(persistent)
{
    while (root_.size() > 1 && root_.back() == '/')
        root_.pop_back();
}

std::string Storage::PathFor(const std::string &name) const { return root_ + "/" + name; }

std::string Storage::IncomingDir() const { return PathFor("incoming"); }

std::string Storage::PendingDataPackPath() const { return PathFor(std::string(kDataPackName) + kPendingSuffix); }

std::string Storage::UsbFolder(const std::string &mountPoint) { return mountPoint + "/" + kUsbFolderName; }

std::string Storage::UsbDataPackPath(const std::string &mountPoint) { return UsbFolder(mountPoint) + "/" + kDataPackName; }

std::string Storage::PendingPathFor(const std::string &packPath) { return packPath + kPendingSuffix; }

std::string Storage::DataPackPath() const
{
    const std::string tv = PathFor(kDataPackName);
    if (IsValidDataPackHeader(tv))
        return tv;
    for (const UsbDrive &drive : ListUsbDrives()) {
        const std::string path = UsbDataPackPath(drive.mountPoint);
        if (IsValidDataPackHeader(path))
            return path;
    }
    return {};
}

bool Storage::HasValidDataPack() const { return !DataPackPath().empty(); }

bool Storage::IsValidDataPackHeader(const std::string &path)
{
    return ValidatePack(path, false);
}

bool Storage::IsValidDataPack(const std::string &path) { return ValidatePack(path, true); }

std::uint64_t Storage::FreeBytes() const
{
    std::error_code ec;
    const fs::space_info info = fs::space(root_, ec);
    return ec ? 0 : static_cast<std::uint64_t>(info.available);
}

std::uint64_t Storage::FileSize(const std::string &path)
{
    std::error_code ec;
    const std::uintmax_t size = fs::file_size(path, ec);
    return ec ? 0 : static_cast<std::uint64_t>(size);
}

int Storage::ApplyPendingFiles() const
{
    int applied = 0;
    std::error_code ec;

    // A replacement Data.rsdk uploaded during the previous session, on the TV
    // or a USB drive. Installing it removes the copies elsewhere, so the one
    // just uploaded is the one used.
    std::vector<std::string> packPaths = { PathFor(kDataPackName) };
    for (const UsbDrive &drive : ListUsbDrives())
        packPaths.push_back(UsbDataPackPath(drive.mountPoint));
    for (const std::string &packPath : packPaths) {
        const std::string pendingPack = PendingPathFor(packPath);
        if (!fs::exists(pendingPack, ec))
            continue;
        if (!IsValidDataPack(pendingPack)) {
            std::fprintf(stderr, "[Storage] Discarding invalid staged pack: %s\n", pendingPack.c_str());
            fs::remove(pendingPack, ec);
            continue;
        }
        fs::rename(pendingPack, packPath, ec);
        if (ec)
            continue;
        ++applied;
        for (const std::string &other : packPaths) {
            if (other != packPath)
                fs::remove(other, ec);
        }
    }

    // Saves and settings uploaded during the previous session: the data
    // directory's in incoming/, a retro game's in incoming/retro/<id>/.
    const auto moveFiles = [&applied](const fs::path &from, const std::string &to) {
        std::error_code listError;
        for (const fs::directory_entry &entry : fs::directory_iterator(from, listError)) {
            const std::string name = entry.path().filename().string();
            std::error_code typeError;
            if (!entry.is_regular_file(typeError) || !IsAllowedUserFileName(name))
                continue;

            std::error_code moveError;
            fs::create_directories(to, moveError);
            fs::rename(entry.path(), to + "/" + name, moveError);
            applied += moveError ? 0 : 1;
        }
    };
    const fs::path incoming = IncomingDir();
    if (fs::is_directory(incoming, ec)) {
        moveFiles(incoming, root_);
        for (const fs::directory_entry &game : fs::directory_iterator(incoming / kSavesFolderName, ec)) {
            const std::string id = game.path().filename().string();
            std::error_code typeError;
            if (game.is_directory(typeError) && IsPlainName(id))
                moveFiles(game.path(), PathFor(std::string(kSavesFolderName) + "/" + id));
        }
    }

    return applied;
}

void Storage::TrimLog() const
{
    const std::string logPath = PathFor(kEngineLogName);
    if (FileSize(logPath) <= kMaxLogBytes)
        return;

    // Logs are only useful for the latest session; start over rather than rotating.
    std::ofstream truncate(logPath, std::ios::binary | std::ios::trunc);
}

std::vector<UserFile> Storage::ListUserFiles(const std::string &subdir) const
{
    std::vector<UserFile> files;
    std::error_code ec;

    const fs::path folder = subdir.empty() ? fs::path(root_) : fs::path(root_) / subdir;
    for (const fs::directory_entry &entry : fs::directory_iterator(folder, ec)) {
        const std::string name = entry.path().filename().string();
        if (!entry.is_regular_file() || !IsAllowedUserFileName(name))
            continue;

        files.push_back(UserFile{ name, FileSize(entry.path().string()), ModificationTime(entry.path()) });
    }

    std::sort(files.begin(), files.end(), [](const UserFile &a, const UserFile &b) { return a.name < b.name; });
    return files;
}

bool Storage::IsPlainName(const std::string &name)
{
    constexpr std::size_t kMaxNameLength = 32;
    return !name.empty() && name.size() <= kMaxNameLength
           && std::all_of(name.begin(), name.end(), [](char c) { return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9'); });
}

bool Storage::IsAllowedUserFileName(const std::string &name)
{
    constexpr std::size_t kMaxNameLength = 64;
    if (name.empty() || name.size() > kMaxNameLength)
        return false;

    const std::size_t dot = name.rfind('.');
    if (dot == std::string::npos || dot == 0)
        return false;

    const std::string extension = name.substr(dot);
    if (extension != ".bin" && extension != ".ini")
        return false;

    return std::all_of(name.begin(), name.begin() + static_cast<std::ptrdiff_t>(dot), [](char c) {
        return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-';
    });
}

} // namespace swm
