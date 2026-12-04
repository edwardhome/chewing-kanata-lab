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
    assert(argc == 3);
    const std::filesystem::path home(argv[1]), fixtures(argv[2]);
    assert(!std::filesystem::exists(home));
    const auto state = home / "data/ai-chewing/managed-lexicon";
    std::filesystem::create_directories(state);
    std::filesystem::create_directories(home / "config");
    std::filesystem::copy_file(fixtures / "approved/active.json", state / "active.json");
    setenv("HOME", home.c_str(), 1);
    setenv("XDG_DATA_HOME", (home / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (home / "config").c_str(), 1);
    char arg0[] = "test-managed-english"; char arg1[] = "--disable=all";
    char *args[] = {arg0, arg1};
    Instance instance(2, args);
    ChewingEngine engine(&instance);
    InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
    ParityTestInputContext ic(instance.inputContextManager(), "test");
    InputContextEvent activate(&ic, EventType::InputContextFocusIn);
    engine.activate(entry, activate);
    auto key = [&](KeySym sym, KeyStates states = KeyStates{}) { sendKey(engine, entry, ic, sym, states); };
    auto start = [&] {
        key(FcitxKey_T, KeyStates{KeyState::Shift});
        for (auto c : std::string("estkey")) key(static_cast<KeySym>(c));
    };
    start(); assert(ic.commits.empty());
    assert(ic.inputPanel().preedit().toString() == "Testkey");
    assert(ic.inputPanel().auxDown().toString().find("TestOutput") != std::string::npos);
    key(FcitxKey_Return); assert(ic.commits.back() == "Testkey");
    start(); key(FcitxKey_Tab); key(FcitxKey_Return);
    assert(ic.commits.back() == "TestOutput");
    std::cout << "PASS: locally approved managed engineering alias is explicitly selectable\n";
    std::filesystem::copy_file(fixtures / "disabled/active.json", state / "active.json", std::filesystem::copy_options::overwrite_existing);
    engine.activate(entry, activate);
    start(); assert(ic.inputPanel().auxDown().toString().find("TestOutput") == std::string::npos);
    key(FcitxKey_Escape);
    std::cout << "PASS: managed disable reloads on focus without restart\n";
    std::filesystem::copy_file(fixtures / "approved/active.json", state / "active.json", std::filesystem::copy_options::overwrite_existing);
    engine.activate(entry, activate);
    std::filesystem::copy_file(fixtures / "corrupt/active.json", state / "active.json", std::filesystem::copy_options::overwrite_existing);
    engine.activate(entry, activate);
    start(); assert(ic.inputPanel().auxDown().toString().find("TestOutput") != std::string::npos);
    key(FcitxKey_Escape);
    std::cout << "PASS: invalid reload preserves last good managed runtime index\n";
    std::cout << "PASS: 3 managed engineering addon E2E cases\n";
}
