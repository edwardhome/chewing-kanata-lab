// SPDX-License-Identifier: MIT
#ifndef FCITX5_APP_RULES_H
#define FCITX5_APP_RULES_H

#include <cstdint>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

namespace chewing_kanata {

enum class AppRuleMode {
    English,
    Bopomofo,
};

struct AppInputRule {
    std::string appId;
    std::string displayName;
    AppRuleMode mode;
};

/**
 * @brief Normalize Linux Wayland/X11 application identifier from Fcitx5 InputContext::program().
 *
 * Wayland clients typically report desktop IDs or binary names (e.g., "org.gnome.Terminal", "code", "firefox");
 * X11 clients report WM_CLASS / /proc/<pid>/comm / executable paths.
 * Returns std::nullopt for empty, control-char, or invalid inputs.
 */
std::optional<std::string> normalizeLinuxAppId(const std::string &raw);

/**
 * @brief Parse and validate version-1 app-rules.json.
 * Invalid entries or duplicates fail the whole document (returns empty vector).
 */
std::vector<AppInputRule> parseAndValidateAppRules(const std::string &jsonStr);

/**
 * @brief Desired Config + Current Visit state machine matching policy-core/src/app_input_rules.rs.
 */
class AppInputRulesEngine {
public:
    static constexpr size_t MAX_RULES_JSON_BYTES = 1048576;
    static constexpr size_t MAX_RULES_COUNT = 256;

    void updateConfig(const std::vector<AppInputRule> &rules);
    void loadFromJsonFile(const std::string &path);

    uint64_t onForegroundAppChanged(const std::string &rawProgram);

    std::optional<AppRuleMode> target(uint64_t expectedGeneration,
                                      const std::string &rawProgram,
                                      bool safe,
                                      bool active,
                                      bool secure) const;

    void manualOverride(uint64_t expectedGeneration,
                        const std::string &rawProgram,
                        AppRuleMode mode);

    uint64_t currentGeneration() const { return generation_; }
    size_t ruleCount() const { return desiredConfig_.size(); }

private:
    struct CurrentVisit {
        std::string appId;
        uint64_t generation = 0;
        std::optional<AppRuleMode> targetMode;
    };

    std::unordered_map<std::string, AppRuleMode> desiredConfig_;
    std::optional<CurrentVisit> currentVisit_;
    uint64_t generation_ = 0;
};

} // namespace chewing_kanata

#endif // FCITX5_APP_RULES_H
