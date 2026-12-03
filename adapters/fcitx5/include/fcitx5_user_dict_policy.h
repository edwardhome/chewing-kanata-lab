// SPDX-License-Identifier: MIT
#ifndef FCITX5_USER_DICT_POLICY_H
#define FCITX5_USER_DICT_POLICY_H

#include <filesystem>
#include <string>

namespace chewing_kanata {

enum class UserDictBackend {
    Sqlite,  // tested Ubuntu 24.04 libchewing 0.6.0
    TrieBuf, // tested Ubuntu 26.04 libchewing 0.11.0 without SQLite
};

/**
 * @brief Detect active libchewing user dictionary backend at runtime.
 *
 * Tested Ubuntu 0.6.0 does not export chewing_version(); Ubuntu 0.11.0 does.
 * This is the supported distribution pair, not general build-capability detection.
 */
UserDictBackend detectUserDictBackend();

/**
 * @brief Explicit backend/format policy with loss prevention.
 *
 * - Clean directory: selects userphrase.sqlite (Sqlite) or userphrase.dat (TrieBuf).
 * - Existing file: validates magic header against active backend.
 *   Never overwrites, migrates, or silently falls back to memory-only on
 *   known incompatible formats or unrecognized headers; throws std::runtime_error.
 * This is not full database-body integrity validation.
 */
std::filesystem::path resolveValidatedUserDictPath(const std::filesystem::path &directory,
                                                   UserDictBackend backend);

} // namespace chewing_kanata

#endif // FCITX5_USER_DICT_POLICY_H
