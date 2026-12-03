// SPDX-License-Identifier: MIT
#include "fcitx5_user_dict_policy.h"

#include <cassert>
#include <cstdlib>
#include <vector>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unistd.h>

using namespace chewing_kanata;

namespace {

std::string readBytes(const std::filesystem::path &p) {
    std::ifstream ifs(p, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(ifs), {});
}

void writeBytes(const std::filesystem::path &p, const std::string &bytes) {
    std::ofstream ofs(p, std::ios::binary);
    ofs.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
}

} // namespace

int main() {
    std::string pattern = (std::filesystem::temp_directory_path() /
                           "ckai-user-dict-policy-test-XXXXXX").string();
    std::vector<char> buffer(pattern.begin(), pattern.end());
    buffer.push_back('\0');
    const char *created = mkdtemp(buffer.data());
    if (!created) throw std::runtime_error("Cannot create isolated test directory");
    const std::filesystem::path root(created);

    const std::string sqliteHeader = std::string("SQLite format 3\0", 16) + "rest";
    const std::string chewHeader = std::string("0N\x0c\x04" "CHEW\x02\x01\x00", 11);
    const std::string chewLongHeader = std::string("\x30\x82\x01\x10\x0c\x04" "CHEW\x02\x01\x00", 13);
    const std::string corruptBytes = "CORRUPT_HEADER_DATA";

    // 1. Clean directories
    {
        auto d = root / "clean";
        std::filesystem::create_directories(d);
        assert(resolveValidatedUserDictPath(d, UserDictBackend::Sqlite) == d / "userphrase.sqlite");
        assert(resolveValidatedUserDictPath(d, UserDictBackend::TrieBuf) == d / "userphrase.dat");
    }

    // 2. Existing valid userphrase.sqlite: ok on Sqlite, throws & preserved on TrieBuf
    {
        auto d = root / "existing-sqlite";
        std::filesystem::create_directories(d);
        writeBytes(d / "userphrase.sqlite", sqliteHeader);
        assert(resolveValidatedUserDictPath(d, UserDictBackend::Sqlite) == d / "userphrase.sqlite");
        bool threw = false;
        try {
            resolveValidatedUserDictPath(d, UserDictBackend::TrieBuf);
        } catch (const std::runtime_error &) {
            threw = true;
        }
        assert(threw);
        assert(readBytes(d / "userphrase.sqlite") == sqliteHeader);
    }

    // 3. Existing valid userphrase.dat: ok on TrieBuf, throws & preserved on Sqlite
    {
        auto d = root / "existing-dat";
        std::filesystem::create_directories(d);
        writeBytes(d / "userphrase.dat", chewHeader);
        assert(resolveValidatedUserDictPath(d, UserDictBackend::TrieBuf) == d / "userphrase.dat");
        writeBytes(d / "userphrase.dat", chewLongHeader);
        assert(resolveValidatedUserDictPath(d, UserDictBackend::TrieBuf) == d / "userphrase.dat");
        bool threw = false;
        try {
            resolveValidatedUserDictPath(d, UserDictBackend::Sqlite);
        } catch (const std::runtime_error &) {
            threw = true;
        }
        assert(threw);
        assert(readBytes(d / "userphrase.dat") == chewLongHeader);
    }

    // 4. Same-name incompatible format (SQLite bytes in userphrase.dat on TrieBuf; CHEW in .sqlite on Sqlite)
    {
        auto d1 = root / "incompat-dat";
        std::filesystem::create_directories(d1);
        writeBytes(d1 / "userphrase.dat", sqliteHeader);
        bool threw1 = false;
        try {
            resolveValidatedUserDictPath(d1, UserDictBackend::TrieBuf);
        } catch (const std::runtime_error &) {
            threw1 = true;
        }
        assert(threw1);
        assert(readBytes(d1 / "userphrase.dat") == sqliteHeader);

        auto d2 = root / "incompat-sqlite";
        std::filesystem::create_directories(d2);
        writeBytes(d2 / "userphrase.sqlite", chewHeader);
        bool threw2 = false;
        try {
            resolveValidatedUserDictPath(d2, UserDictBackend::Sqlite);
        } catch (const std::runtime_error &) {
            threw2 = true;
        }
        assert(threw2);
        assert(readBytes(d2 / "userphrase.sqlite") == chewHeader);
    }

    // 5. Unrecognized headers: throws and preserves both files unchanged
    {
        auto d1 = root / "corrupt-sqlite";
        std::filesystem::create_directories(d1);
        writeBytes(d1 / "userphrase.sqlite", corruptBytes);
        bool threw1 = false;
        try {
            resolveValidatedUserDictPath(d1, UserDictBackend::Sqlite);
        } catch (const std::runtime_error &) {
            threw1 = true;
        }
        assert(threw1);
        assert(readBytes(d1 / "userphrase.sqlite") == corruptBytes);

        auto d2 = root / "corrupt-dat";
        std::filesystem::create_directories(d2);
        writeBytes(d2 / "userphrase.dat", corruptBytes);
        bool threw2 = false;
        try {
            resolveValidatedUserDictPath(d2, UserDictBackend::TrieBuf);
        } catch (const std::runtime_error &) {
            threw2 = true;
        }
        assert(threw2);
        assert(readBytes(d2 / "userphrase.dat") == corruptBytes);
    }

    std::filesystem::remove_all(root);
    std::cout << "All 5 user_dict_policy loss-prevention test suites passed." << std::endl;
    return 0;
}
