// SPDX-License-Identifier: MIT
// Headless regression test for real-engine userphrase persistence across
// ChewingEngine destruction/recreation on both libchewing 0.6.0 (24.04) and 0.11.0 (26.04),
// with explicit negative controls, exact lengths, cursor directions, and safe temp paths.
#include "eim.h"
#include "fcitx5_engineering_lexicon.h"
#include "fcitx5_user_dict_policy.h"

#include <chewing.h>
#include <fcitx-config/rawconfig.h>
#include <fcitx/candidatelist.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodentry.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>

#include <cassert>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using namespace fcitx;

namespace {

class UserphraseTestIC final : public InputContext {
public:
    explicit UserphraseTestIC(InputContextManager &manager)
        : InputContext(manager, "userphrase-test") {
        created();
    }
    ~UserphraseTestIC() override { destroy(); }
    const char *frontend() const override { return "test"; }
    std::vector<std::string> commits;

protected:
    void commitStringImpl(const std::string &text) override { commits.push_back(text); }
    void deleteSurroundingTextImpl(int, unsigned int) override {}
    void forwardKeyImpl(const ForwardKeyEvent &) override {}
    void updatePreeditImpl() override {}
};

void sendKey(ChewingEngine &engine,
             const InputMethodEntry &entry,
             UserphraseTestIC &ic,
             KeySym sym,
             KeyStates states = KeyStates(),
             int timeMs = 0) {
    KeyEvent ev(&ic, Key(sym, states), false, timeMs);
    engine.keyEvent(entry, ev);
}

void typeKeys(ChewingEngine &engine,
              const InputMethodEntry &entry,
              UserphraseTestIC &ic,
              const std::string &keys,
              int &t) {
    for (char c : keys) {
        KeySym sym = (c == ' ') ? FcitxKey_space : static_cast<KeySym>(static_cast<unsigned char>(c));
        sendKey(engine, entry, ic, sym, KeyStates(), t += 10);
    }
}

std::string preeditString(ChewingContext *ctx) {
    UniqueCPtr<char, chewing_free> buf(chewing_buffer_String(ctx));
    return buf ? std::string(buf.get()) : std::string();
}

size_t utf8CharCount(const std::string &s) {
    size_t count = 0;
    for (unsigned char c : s) {
        if ((c & 0xC0) != 0x80) ++count;
    }
    return count;
}

std::vector<std::string> candidateStrings(UserphraseTestIC &ic) {
    std::vector<std::string> out;
    auto candList = ic.inputPanel().candidateList();
    if (!candList) return out;
    for (int i = 0; i < candList->size(); ++i) {
        out.push_back(candList->candidate(i).text().toString());
    }
    return out;
}

bool containsCandidate(const std::vector<std::string> &cands, const std::string &target) {
    for (const auto &c : cands) {
        if (c == target) return true;
    }
    return false;
}

void setTempEnv(const std::filesystem::path &base) {
    std::filesystem::create_directories(base / "data");
    std::filesystem::create_directories(base / "config");
    setenv("HOME", base.c_str(), 1);
    setenv("XDG_DATA_HOME", (base / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (base / "config").c_str(), 1);
}

} // namespace

int main(int argc, char **argv) {
    if (argc != 2) {
        std::cerr << "Usage: " << argv[0] << " <nonexistent-new-temp-dir>\n";
        return 2;
    }
    std::filesystem::path tempRoot(argv[1]);
    std::error_code ec;
    if (std::filesystem::exists(std::filesystem::symlink_status(tempRoot, ec))) {
        std::cerr << "Refusing existing path (must be a new nonexistent directory): " << tempRoot << "\n";
        return 2;
    }
    if (!tempRoot.has_parent_path() || !std::filesystem::is_directory(tempRoot.parent_path())) {
        std::cerr << "Parent directory must exist: " << tempRoot << "\n";
        return 2;
    }
    std::filesystem::create_directory(tempRoot);

    const auto backend = chewing_kanata::detectUserDictBackend();
    int t = 100;

    // Synthetic phrases & their exact space-separated bopomofo strings
    struct Case {
        std::string keys;
        std::string bopomofo;
        size_t expectedLen;
        KeySym ctrlDigit;
        bool forward;
        std::string savedPhrase;
    };
    std::vector<Case> cases = {
        {"hk4j8 ", "ㄘㄜˋ ㄨㄚ", 2, FcitxKey_2, true, ""},
        {"hk4j8 dj4", "ㄘㄜˋ ㄨㄚ ㄎㄨˋ", 3, FcitxKey_3, true, ""},
        {"hk4j8 dj4g4", "ㄘㄜˋ ㄨㄚ ㄎㄨˋ ㄕˋ", 4, FcitxKey_4, true, ""},
        {"hk4j8 dj4g418 ", "ㄘㄜˋ ㄨㄚ ㄎㄨˋ ㄕˋ ㄅㄚ", 5, FcitxKey_5, true, ""},
        {"dj4j8 ", "ㄎㄨˋ ㄨㄚ", 2, FcitxKey_2, false, ""},
    };

    // --- Negative control: identical path WITHOUT Ctrl must NOT persist userphrase ---
    const auto negRoot = tempRoot / "no-ctrl";
    setTempEnv(negRoot);
    std::string negPhrase;
    {
        char arg0[] = "test-userphrase-noctrl";
        char arg1[] = "--disable=all";
        char *fargv[] = {arg0, arg1};
        Instance instance(2, fargv);
        ChewingEngine engine(&instance);
        // This persistence fixture opens a whole phrase from its trailing cursor.
        chewing_set_phraseChoiceRearward(engine.context(), 1);
        chewing_set_autoLearn(engine.context(), AUTOLEARN_DISABLED); // Disable auto-learn so only Ctrl+N can save
        InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
        UserphraseTestIC ic(instance.inputContextManager());

        typeKeys(engine, entry, ic, cases[0].keys, t);
        negPhrase = preeditString(engine.context());
        assert(utf8CharCount(negPhrase) == 2);
        // Must not exist before saving
        assert(chewing_userphrase_lookup(engine.context(), negPhrase.c_str(), cases[0].bopomofo.c_str()) == 0);
        sendKey(engine, entry, ic, FcitxKey_Home, KeyStates(), t += 10);
        // Intentionally NO Ctrl+2 here!
        sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);
    }
    {
        char arg0[] = "test-userphrase-noctrl-reopen";
        char arg1[] = "--disable=all";
        char *fargv[] = {arg0, arg1};
        Instance instance(2, fargv);
        ChewingEngine engine(&instance);
        // This persistence fixture opens a whole phrase from its trailing cursor.
        chewing_set_phraseChoiceRearward(engine.context(), 1);
        chewing_set_autoLearn(engine.context(), AUTOLEARN_DISABLED); // Disable auto-learn so only Ctrl+N can save
        InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
        UserphraseTestIC ic(instance.inputContextManager());

        assert(chewing_userphrase_lookup(engine.context(), negPhrase.c_str(), cases[0].bopomofo.c_str()) == 0);
        typeKeys(engine, entry, ic, cases[0].keys, t);
        sendKey(engine, entry, ic, FcitxKey_Down, KeyStates(), t += 10);
        assert(!containsCandidate(candidateStrings(ic), negPhrase));
    }

    // --- Positive test: save Ctrl+2/3/4/5 (forward) & Ctrl+2 (backward) ---
    const auto posRoot = tempRoot / "with-ctrl";
    setTempEnv(posRoot);
    {
        char arg0[] = "test-userphrase-save";
        char arg1[] = "--disable=all";
        char *fargv[] = {arg0, arg1};
        Instance instance(2, fargv);
        ChewingEngine engine(&instance);
        // This persistence fixture opens a whole phrase from its trailing cursor.
        chewing_set_phraseChoiceRearward(engine.context(), 1);
        chewing_set_autoLearn(engine.context(), AUTOLEARN_DISABLED); // Disable auto-learn so only Ctrl+N can save
        InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
        UserphraseTestIC ic(instance.inputContextManager());

        for (auto &c : cases) {
            RawConfig rc;
            rc.setValueByPath("AddPhraseForward", c.forward ? "True" : "False");
            engine.setConfig(rc);

            typeKeys(engine, entry, ic, c.keys, t);
            c.savedPhrase = preeditString(engine.context());
            assert(utf8CharCount(c.savedPhrase) == c.expectedLen);
            // Negative control before Ctrl: must not be in userphrase dict yet
            assert(chewing_userphrase_lookup(engine.context(), c.savedPhrase.c_str(), c.bopomofo.c_str()) == 0);

            if (c.forward) {
                sendKey(engine, entry, ic, FcitxKey_Home, KeyStates(), t += 10);
            }
            sendKey(engine, entry, ic, c.ctrlDigit, KeyStates{KeyState::Ctrl}, t += 10);
            assert(chewing_userphrase_lookup(engine.context(), c.savedPhrase.c_str(), c.bopomofo.c_str()) == 1);
            sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);
        }
    }

    // --- Reopen fresh Instance + ChewingEngine and verify direct lookup + native candidates ---
    {
        char arg0[] = "test-userphrase-reopen";
        char arg1[] = "--disable=all";
        char *fargv[] = {arg0, arg1};
        Instance instance(2, fargv);
        ChewingEngine engine(&instance);
        // This persistence fixture opens a whole phrase from its trailing cursor.
        chewing_set_phraseChoiceRearward(engine.context(), 1);
        chewing_set_autoLearn(engine.context(), AUTOLEARN_DISABLED); // Disable auto-learn so only Ctrl+N can save
        InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
        UserphraseTestIC ic(instance.inputContextManager());

        for (const auto &c : cases) {
            assert(chewing_userphrase_lookup(engine.context(), c.savedPhrase.c_str(), c.bopomofo.c_str()) == 1);
            typeKeys(engine, entry, ic, c.keys, t);
            sendKey(engine, entry, ic, FcitxKey_Down, KeyStates(), t += 10);
            auto cands = candidateStrings(ic);
            assert(containsCandidate(cands, c.savedPhrase));
            InputContextEvent resetEv(&ic, EventType::InputContextReset);
            engine.reset(entry, resetEv);
        }
    }

    // Synthetic phrases do not match the fallback engineering catalog.
    // This does not prove isolation of the runtime loaded 170-entry catalog.
    chewing_kanata::EngineeringLexicon catalog;
    for (const auto &c : cases) {
        assert(catalog.completions(c.savedPhrase).empty());
    }

    const auto expectedFile = (backend == chewing_kanata::UserDictBackend::TrieBuf)
        ? (posRoot / "data/ai-chewing/userphrase.dat")
        : (posRoot / "data/ai-chewing/userphrase.sqlite");
    assert(std::filesystem::exists(expectedFile));
    assert(std::filesystem::file_size(expectedFile) > 0);
    assert(!std::filesystem::exists(posRoot / "data/chewing"));
    assert(!std::filesystem::exists(posRoot / ".chewing"));

    std::cout << "PASS: all 5 userphrase save/reopen/readback cases + no-Ctrl negative control passed\n";
    return 0;
}
