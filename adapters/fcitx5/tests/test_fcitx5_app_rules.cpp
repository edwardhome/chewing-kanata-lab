// SPDX-License-Identifier: MIT
#include "fcitx5_app_rules.h"

#include <cassert>
#include <iostream>

using namespace chewing_kanata;

static void testNormalizeLinuxAppId() {
    assert(normalizeLinuxAppId("code") == "code");
    assert(normalizeLinuxAppId("/usr/bin/Code") == "code");
    assert(normalizeLinuxAppId("org.gnome.Terminal.desktop") == "org.gnome.terminal");
    assert(!normalizeLinuxAppId("").has_value());
    assert(!normalizeLinuxAppId("   ").has_value());
    assert(!normalizeLinuxAppId("../evil").has_value());
    assert(!normalizeLinuxAppId("bad\napp").has_value());
}

static void testParseAndValidate() {
    const std::string valid = R"({
        "version": 1,
        "rules": [
            {"app_id": "/usr/bin/code", "display_name": "VS Code", "mode": "english"},
            {"app_id": "firefox", "display_name": "Firefox", "mode": "bopomofo"}
        ]
    })";
    auto rules = parseAndValidateAppRules(valid);
    assert(rules.size() == 2);
    assert(rules[0].appId == "code" && rules[0].mode == AppRuleMode::English);
    assert(rules[1].appId == "firefox" && rules[1].mode == AppRuleMode::Bopomofo);

    // Duplicate fails whole document
    const std::string dup = R"({
        "version": 1,
        "rules": [
            {"app_id": "code", "display_name": "VS Code", "mode": "english"},
            {"app_id": "/usr/bin/CODE", "display_name": "Code2", "mode": "bopomofo"}
        ]
    })";
    assert(parseAndValidateAppRules(dup).empty());
    assert(parseAndValidateAppRules(R"({"version": 2, "rules": []})").empty());
}

static void testVisitStateMachineAndNextVisitOnly() {
    AppInputRulesEngine eng;
    eng.updateConfig({{"code", "VS Code", AppRuleMode::English},
                      {"firefox", "Firefox", AppRuleMode::Bopomofo}});

    uint64_t g1 = eng.onForegroundAppChanged("code");
    assert(eng.target(g1, "code", true, true, false) == AppRuleMode::English);
    // Secure field blocks rule application
    assert(!eng.target(g1, "code", true, true, true).has_value());
    // Stale generation ignored
    assert(!eng.target(g1 + 99, "code", true, true, false).has_value());

    // Manual override persists for current visit
    eng.manualOverride(g1, "code", AppRuleMode::Bopomofo);
    assert(eng.target(g1, "code", true, true, false) == AppRuleMode::Bopomofo);
    // Same app focus doesn't reset manual override
    uint64_t g1Same = eng.onForegroundAppChanged("/usr/bin/code");
    assert(g1Same == g1);
    assert(eng.target(g1, "code", true, true, false) == AppRuleMode::Bopomofo);

    // Config update is next-visit-only
    eng.updateConfig({{"code", "VS Code", AppRuleMode::English}});
    assert(eng.target(g1, "code", true, true, false) == AppRuleMode::Bopomofo);

    // Switch away and back -> new visit picks up config
    uint64_t g2 = eng.onForegroundAppChanged("firefox");
    assert(g2 > g1);
    uint64_t g3 = eng.onForegroundAppChanged("code");
    assert(g3 > g2);
    assert(eng.target(g3, "code", true, true, false) == AppRuleMode::English);
    uint64_t unruled = eng.onForegroundAppChanged("unlisted-app");
    eng.manualOverride(unruled, "unlisted-app", AppRuleMode::English);
    assert(!eng.target(unruled, "unlisted-app", true, true, false));
}

int main() {
    testNormalizeLinuxAppId();
    testParseAndValidate();
    testVisitStateMachineAndNextVisitOnly();
    std::cout << "All 3 Fcitx5 app input rules test suites passed." << std::endl;
    return 0;
}
