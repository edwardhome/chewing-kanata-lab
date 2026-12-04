// SPDX-License-Identifier: MIT
#include "fcitx5_app_rules.h"
#include "fcitx5_json.h"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <sstream>
#include <unordered_set>

namespace chewing_kanata {

namespace {

constexpr size_t MAX_APP_ID_CHARS = 256;
constexpr size_t MAX_DISPLAY_NAME_CHARS = 256;

bool hasControlChars(const std::string &s) {
    for (unsigned char c : s) {
        if (c < 0x20 || c == 0x7F) return true;
    }
    return false;
}

std::string toLowerAscii(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return s;
}

std::string trim(const std::string &s) {
    size_t start = 0;
    while (start < s.size() && std::isspace(static_cast<unsigned char>(s[start]))) ++start;
    size_t end = s.size();
    while (end > start && std::isspace(static_cast<unsigned char>(s[end - 1]))) --end;
    return s.substr(start, end - start);
}

} // namespace

std::optional<std::string> normalizeLinuxAppId(const std::string &raw) {
    std::string t = trim(raw);
    if (t.empty() || t.size() > MAX_APP_ID_CHARS || hasControlChars(t)) {
        return std::nullopt;
    }
    if (t.find("..") != std::string::npos) {
        return std::nullopt;
    }
    // If an executable path is provided (e.g. /usr/bin/code), take basename.
    size_t slash = t.find_last_of('/');
    if (slash != std::string::npos) {
        t = t.substr(slash + 1);
    }
    size_t bslash = t.find_last_of('\\');
    if (bslash != std::string::npos) {
        t = t.substr(bslash + 1);
    }
    t = toLowerAscii(trim(t));
    if (t.size() > 8 && t.compare(t.size() - 8, 8, ".desktop") == 0) {
        t.erase(t.size() - 8);
    }
    if (t.empty()) {
        return std::nullopt;
    }
    return t;
}

std::vector<AppInputRule> parseAndValidateAppRules(const std::string &jsonStr) {
    if (jsonStr.size() > AppInputRulesEngine::MAX_RULES_JSON_BYTES) {
        return {};
    }
    std::string trimmed = trim(jsonStr);
    if (trimmed.empty()) {
        return {};
    }
    auto root = parseJson(trimmed, AppInputRulesEngine::MAX_RULES_JSON_BYTES);
    if (!root || !root->isObject()) {
        return {};
    }
    const auto *verVal = root->get("version");
    const auto *rulesVal = root->get("rules");
    if (!verVal || !rulesVal || verVal->asInt() != 1 || !rulesVal->isArray()) {
        return {};
    }
    const auto *arr = rulesVal->asArray();
    if (arr->size() > AppInputRulesEngine::MAX_RULES_COUNT) {
        return {};
    }

    std::vector<AppInputRule> out;
    out.reserve(arr->size());
    std::unordered_set<std::string> seen;

    for (const auto &item : *arr) {
        if (!item.isObject()) return {};
        const auto *idVal = item.get("app_id");
        const auto *nameVal = item.get("display_name");
        const auto *modeVal = item.get("mode");
        if (!idVal || !nameVal || !modeVal ||
            !idVal->isString() || !nameVal->isString() || !modeVal->isString()) {
            return {};
        }
        auto normId = normalizeLinuxAppId(*idVal->asString());
        if (!normId) return {};
        std::string disp = trim(*nameVal->asString());
        if (disp.empty() || disp.size() > MAX_DISPLAY_NAME_CHARS || hasControlChars(disp)) {
            return {};
        }
        AppRuleMode mode;
        const std::string &m = *modeVal->asString();
        if (m == "english") mode = AppRuleMode::English;
        else if (m == "bopomofo") mode = AppRuleMode::Bopomofo;
        else return {};

        if (!seen.insert(*normId).second) {
            return {}; // Duplicate app_id fails whole document
        }
        out.push_back(AppInputRule{*normId, disp, mode});
    }
    return out;
}

void AppInputRulesEngine::updateConfig(const std::vector<AppInputRule> &rules) {
    desiredConfig_.clear();
    for (const auto &r : rules) {
        if (auto norm = normalizeLinuxAppId(r.appId)) {
            desiredConfig_.emplace(*norm, r.mode);
        }
    }
}

void AppInputRulesEngine::loadFromJsonFile(const std::string &path) {
    std::ifstream ifs(path);
    if (!ifs) {
        desiredConfig_.clear();
        return;
    }
    std::string contents(MAX_RULES_JSON_BYTES + 1, '\0');
    ifs.read(contents.data(), contents.size());
    contents.resize(static_cast<size_t>(ifs.gcount()));
    updateConfig(parseAndValidateAppRules(contents));
}

uint64_t AppInputRulesEngine::onForegroundAppChanged(const std::string &rawProgram) {
    auto norm = normalizeLinuxAppId(rawProgram);
    if (!norm) {
        if (currentVisit_.has_value()) {
            ++generation_;
            currentVisit_.reset();
        }
        return generation_;
    }
    if (currentVisit_ && currentVisit_->appId == *norm) {
        return currentVisit_->generation;
    }
    ++generation_;
    std::optional<AppRuleMode> initialMode;
    auto it = desiredConfig_.find(*norm);
    if (it != desiredConfig_.end()) {
        initialMode = it->second;
    }
    currentVisit_ = CurrentVisit{*norm, generation_, initialMode};
    return generation_;
}

std::optional<AppRuleMode> AppInputRulesEngine::target(uint64_t expectedGeneration,
                                                       const std::string &rawProgram,
                                                       bool safe,
                                                       bool active,
                                                       bool secure) const {
    if (secure || !active || !safe || !currentVisit_) {
        return std::nullopt;
    }
    auto norm = normalizeLinuxAppId(rawProgram);
    if (!norm) {
        return std::nullopt;
    }
    if (currentVisit_->generation != expectedGeneration || currentVisit_->appId != *norm) {
        return std::nullopt;
    }
    return currentVisit_->targetMode;
}

void AppInputRulesEngine::manualOverride(uint64_t expectedGeneration,
                                          const std::string &rawProgram,
                                          AppRuleMode mode) {
    if (!currentVisit_) return;
    auto norm = normalizeLinuxAppId(rawProgram);
    if (!norm) return;
    if (currentVisit_->generation == expectedGeneration && currentVisit_->appId == *norm &&
        currentVisit_->targetMode.has_value()) {
        currentVisit_->targetMode = mode;
    }
}

} // namespace chewing_kanata
