// SPDX-License-Identifier: MIT
// Headless regression test for real-engine userphrase persistence across
// ChewingEngine destruction/recreation on both libchewing 0.6.0 (24.04) and 0.11.0 (26.04).
#include "eim.h"
#include "fcitx5_engineering_lexicon.h"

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
#include <filesystem>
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

} // namespace

int main(int argc, char **argv) {
    if (argc != 2) {
        std::cerr << "Usage: " << argv[0] << " <temp-home>\n";
        return 2;
    }
    std::filesystem::path tempHome(argv[1]);
    std::filesystem::remove_all(tempHome);
    std::filesystem::create_directories(tempHome / "data");
    std::filesystem::create_directories(tempHome / "config");
    setenv("HOME", tempHome.c_str(), 1);
    setenv("XDG_DATA_HOME", (tempHome / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (tempHome / "config").c_str(), 1);

    std::string phrase2, phrase3, phrase4, phrase5, phraseBackward;
    int t = 100;

    // Session 1: save phrases via Ctrl+2/3/4/5 (forward) and Ctrl+2 (backward), then destroy engine.
    {
        char arg0[] = "test-userphrase-e2e";
        char arg1[] = "--disable=all";
        char *fargv[] = {arg0, arg1};
        Instance instance(2, fargv);
        ChewingEngine engine(&instance);
        InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
        UserphraseTestIC ic(instance.inputContextManager());

        // 1. Ctrl+2 (forward: AddPhraseForward = true)
        typeKeys(engine, entry, ic, "hk4j8 ", t);
        phrase2 = preeditString(engine.context());
        assert(!phrase2.empty());
        sendKey(engine, entry, ic, FcitxKey_Home, KeyStates(), t += 10);
        sendKey(engine, entry, ic, FcitxKey_2, KeyStates{KeyState::Ctrl}, t += 10);
        sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);

        // 2. Ctrl+3 (forward)
        typeKeys(engine, entry, ic, "hk4j8 dk4", t);
        phrase3 = preeditString(engine.context());
        assert(!phrase3.empty());
        sendKey(engine, entry, ic, FcitxKey_Home, KeyStates(), t += 10);
        sendKey(engine, entry, ic, FcitxKey_3, KeyStates{KeyState::Ctrl}, t += 10);
        sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);

        // 3. Ctrl+4 (forward)
        typeKeys(engine, entry, ic, "hk4j8 dk4g4", t);
        phrase4 = preeditString(engine.context());
        assert(!phrase4.empty());
        sendKey(engine, entry, ic, FcitxKey_Home, KeyStates(), t += 10);
        sendKey(engine, entry, ic, FcitxKey_4, KeyStates{KeyState::Ctrl}, t += 10);
        sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);

        // 4. Ctrl+5 (forward)
        typeKeys(engine, entry, ic, "hk4j8 dk4g418 ", t);
        phrase5 = preeditString(engine.context());
        assert(!phrase5.empty());
        sendKey(engine, entry, ic, FcitxKey_Home, KeyStates(), t += 10);
        sendKey(engine, entry, ic, FcitxKey_5, KeyStates{KeyState::Ctrl}, t += 10);
        sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);

        // 5. Ctrl+2 (backward: AddPhraseForward = false, cursor stays at end)
        RawConfig rc;
        rc.setValueByPath("AddPhraseForward", "False");
        engine.setConfig(rc);
        typeKeys(engine, entry, ic, "dk4j8 ", t);
        phraseBackward = preeditString(engine.context());
        assert(!phraseBackward.empty());
        sendKey(engine, entry, ic, FcitxKey_2, KeyStates{KeyState::Ctrl}, t += 10);
        sendKey(engine, entry, ic, FcitxKey_Return, KeyStates(), t += 10);
    }

    // Session 2: reopen fresh Instance + ChewingEngine and verify native candidate discovery.
    {
        char arg0[] = "test-userphrase-e2e-reopen";
        char arg1[] = "--disable=all";
        char *fargv[] = {arg0, arg1};
        Instance instance(2, fargv);
        ChewingEngine engine(&instance);
        InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
        UserphraseTestIC ic(instance.inputContextManager());

        auto verifyPhrase = [&](const std::string &keys, const std::string &expectedPhrase) {
            typeKeys(engine, entry, ic, keys, t);
            sendKey(engine, entry, ic, FcitxKey_Down, KeyStates(), t += 10);
            auto cands = candidateStrings(ic);
            assert(containsCandidate(cands, expectedPhrase));
            InputContextEvent resetEv(&ic, EventType::InputContextReset);
            engine.reset(entry, resetEv);
        };

        verifyPhrase("hk4j8 ", phrase2);
        verifyPhrase("hk4j8 dk4", phrase3);
        verifyPhrase("hk4j8 dk4g4", phrase4);
        verifyPhrase("hk4j8 dk4g418 ", phrase5);
        verifyPhrase("dk4j8 ", phraseBackward);
    }

    // Verify isolation from English/chemical catalog and personal dictionaries.
    chewing_kanata::EngineeringLexicon catalog;
    assert(catalog.completions(phrase2).empty());
    assert(catalog.completions(phrase3).empty());

    const auto datFile = tempHome / "data/ai-chewing/userphrase.dat";
    assert(std::filesystem::exists(datFile));
    assert(std::filesystem::file_size(datFile) > 0);
    assert(!std::filesystem::exists(tempHome / "data/chewing"));
    assert(!std::filesystem::exists(tempHome / ".chewing"));

    std::cout << "PASS: all 5 real-engine userphrase save/reopen/readback cases passed (Ctrl+2/3/4/5 + direction + isolation)\n";
    return 0;
}
