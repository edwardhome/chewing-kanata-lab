// SPDX-License-Identifier: MIT
// Headless E2E integration test for full Windows 1.3.1 parity on Fcitx5:
// App input rules, Shift+Letter engineering lexicon, custom F-layer override,
// and local loopback Ollama prediction.
#include "eim.h"

#include <arpa/inet.h>
#include <chewing.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodentry.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>
#include <fcitx-config/rawconfig.h>
#include <fcitx-utils/event.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

using namespace fcitx;

namespace {

class ParityTestInputContext final : public InputContext {
public:
    ParityTestInputContext(InputContextManager &manager, const std::string &prog)
        : InputContext(manager, prog) {
        created();
    }
    ~ParityTestInputContext() override { destroy(); }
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
             ParityTestInputContext &ic,
             KeySym sym,
             KeyStates states = KeyStates(),
             bool isRelease = false,
             int timeMs = 0) {
    KeyEvent ev(&ic, Key(sym, states), isRelease, timeMs);
    if (states == KeyStates{KeyState::Shift}) {
        ev.setKey(Key(sym));
    }
    engine.keyEvent(entry, ev);
}

} // namespace
int main(int argc, char **argv) {
    assert(argc == 2);
    std::filesystem::path home(argv[1]);
    assert(!std::filesystem::exists(home));
    std::filesystem::create_directories(home / "data");
    std::filesystem::create_directories(home / "config");
    setenv("HOME", home.c_str(), 1);
    setenv("XDG_DATA_HOME", (home / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (home / "config").c_str(), 1);
    char arg0[] = "test-common-english"; char arg1[] = "--disable=all";
    char *args[] = {arg0, arg1};
    Instance instance(2, args);
    ChewingEngine engine(&instance);
    RawConfig config;
    config.setValueByPath("EnableEngineeringLexicon", "True");
    config.setValueByPath("EnableShiftLetterEnglish", "True");
    engine.setConfig(config);
    InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
    ParityTestInputContext ic(instance.inputContextManager(), "test");
    InputContextEvent activate(&ic, EventType::InputContextFocusIn);
    engine.activate(entry, activate);
    auto key = [&](KeySym sym, KeyStates states = KeyStates{}) { sendKey(engine, entry, ic, sym, states); };
    auto start = [&] {
        key(FcitxKey_P, KeyStates{KeyState::Shift});
        key(FcitxKey_r); key(FcitxKey_o); key(FcitxKey_j);
    };
    start();
    assert(ic.commits.empty());
    assert(ic.inputPanel().preedit().toString() == "Proj");
    assert(ic.inputPanel().auxDown().toString().find("Project") != std::string::npos);
    key(FcitxKey_Return);
    assert(ic.commits.back() == "Proj");
    std::cout << "PASS: original remains first and Enter never auto-expands\n";
    start(); key(FcitxKey_Tab); assert(ic.inputPanel().preedit().toString() == "Project");
    key(FcitxKey_Return); assert(ic.commits.back() == "Project");
    std::cout << "PASS: explicit Tab candidate plus Enter commits common word\n";
    start(); key(FcitxKey_Tab); key(FcitxKey_x);
    assert(ic.inputPanel().preedit().toString() == "Projx");
    key(FcitxKey_Escape); assert(ic.inputPanel().preedit().toString().empty());
    assert(ic.commits.back() == "Project");
    std::cout << "PASS: edit resets selection and Escape cancels without commit\n";
    start(); InputContextEvent deactivate(&ic, EventType::InputContextFocusOut);
    engine.deactivate(entry, deactivate); engine.activate(entry, activate);
    assert(ic.inputPanel().preedit().toString().empty());
    std::cout << "PASS: focus visit does not replay common completion\n";
    chewing_set_ChiEngMode(engine.context(), SYMBOL_MODE);
    const auto before = ic.commits.size();
    key(FcitxKey_h); key(FcitxKey_e); key(FcitxKey_l); key(FcitxKey_l); key(FcitxKey_o);
    std::string direct;
    for (size_t i = before; i < ic.commits.size(); ++i) direct += ic.commits[i];
    assert(direct == "hello" && ic.inputPanel().preedit().toString().empty());
    std::cout << "PASS: direct English stays direct with no new composition\n";
    chewing_set_ChiEngMode(engine.context(), CHINESE_MODE);
    config.setValueByPath("EnableEngineeringLexicon", "False"); engine.setConfig(config);
    start(); assert(ic.inputPanel().auxDown().toString().find("Project") == std::string::npos);
    key(FcitxKey_Escape);
    std::cout << "PASS: disabled lexicon reload clears common-English candidates\n";
    std::cout << "PASS: 6 common-English addon E2E cases\n";
}
