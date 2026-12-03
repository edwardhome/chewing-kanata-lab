// SPDX-License-Identifier: MIT
#include "fcitx5_user_dict_policy.h"

#include <array>
#include <cstring>
#include <dlfcn.h>
#include <fstream>
#include <stdexcept>

namespace chewing_kanata {

namespace {

enum class FileMagic {
    Sqlite3,
    ChewTrie,
    UnknownOrCorrupt,
};

FileMagic inspectFileMagic(const std::filesystem::path &path) {
    std::ifstream ifs(path, std::ios::binary);
    if (!ifs) {
        return FileMagic::UnknownOrCorrupt;
    }
    std::array<unsigned char, 16> buf{};
    ifs.read(reinterpret_cast<char *>(buf.data()), static_cast<std::streamsize>(buf.size()));
    const std::streamsize n = ifs.gcount();
    static constexpr char kSqliteMagic[16] = "SQLite format 3";
    if (n == 16 && std::memcmp(buf.data(), kSqliteMagic, 16) == 0) {
        return FileMagic::Sqlite3;
    }
    // libchewing 0.9+/0.11+ TrieBuf uses ASN.1 DER SEQUENCE (0x30) + length + UTF8String(0x0C, 0x04, "CHEW").
    if (n >= 8 && buf[0] == 0x30) {
        size_t hdrOff = 0;
        if ((buf[1] & 0x80) == 0) {
            hdrOff = 2;
        } else {
            const size_t lenBytes = buf[1] & 0x7F;
            if (lenBytes >= 1 && lenBytes <= 4) {
                hdrOff = 2 + lenBytes;
            }
        }
        if (hdrOff > 0 && static_cast<size_t>(n) >= hdrOff + 6 &&
            buf[hdrOff] == 0x0C && buf[hdrOff + 1] == 0x04 &&
            std::memcmp(buf.data() + hdrOff + 2, "CHEW", 4) == 0) {
            return FileMagic::ChewTrie;
        }
    }
    return FileMagic::UnknownOrCorrupt;
}

bool entryExistsOrSymlink(const std::filesystem::path &p) {
    std::error_code ec;
    auto st = std::filesystem::symlink_status(p, ec);
    return !ec && std::filesystem::exists(st);
}

} // namespace

UserDictBackend detectUserDictBackend() {
    using VersionFn = const char *(*)();
    auto fn = reinterpret_cast<VersionFn>(dlsym(RTLD_DEFAULT, "chewing_version"));
    if (fn && fn() != nullptr) {
        return UserDictBackend::TrieBuf;
    }
    return UserDictBackend::Sqlite;
}

std::filesystem::path resolveValidatedUserDictPath(const std::filesystem::path &directory,
                                                   UserDictBackend backend) {
    const auto sqlitePath = directory / "userphrase.sqlite";
    const auto datPath = directory / "userphrase.dat";

    const bool hasSqlite = entryExistsOrSymlink(sqlitePath);
    const bool hasDat = entryExistsOrSymlink(datPath);

    if (hasSqlite) {
        if (std::filesystem::is_symlink(sqlitePath) || !std::filesystem::is_regular_file(sqlitePath)) {
            throw std::runtime_error(
                "AI Chewing refused non-regular userphrase.sqlite and retained it unchanged.");
        }
        if (backend != UserDictBackend::Sqlite) {
            throw std::runtime_error(
                "Existing userphrase.sqlite is incompatible with libchewing 0.11 TrieBuf backend; "
                "retained unchanged without automatic migration or memory-only fallback.");
        }
        if (inspectFileMagic(sqlitePath) != FileMagic::Sqlite3) {
            throw std::runtime_error(
                "Existing userphrase.sqlite is corrupt or incompatible with SQLite backend; "
                "retained unchanged without overwriting.");
        }
        return sqlitePath;
    }

    if (hasDat) {
        if (std::filesystem::is_symlink(datPath) || !std::filesystem::is_regular_file(datPath)) {
            throw std::runtime_error(
                "AI Chewing refused non-regular userphrase.dat and retained it unchanged.");
        }
        if (backend != UserDictBackend::TrieBuf) {
            throw std::runtime_error(
                "Existing userphrase.dat is incompatible with libchewing 0.6 SQLite backend; "
                "retained unchanged without automatic migration or overwriting.");
        }
        if (inspectFileMagic(datPath) != FileMagic::ChewTrie) {
            throw std::runtime_error(
                "Existing userphrase.dat is corrupt or incompatible with TrieBuf backend; "
                "retained unchanged without overwriting.");
        }
        return datPath;
    }

    // Clean directory: use each backend's native supported path.
    return (backend == UserDictBackend::TrieBuf) ? datPath : sqlitePath;
}

} // namespace chewing_kanata
