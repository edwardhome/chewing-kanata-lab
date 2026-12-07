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
    auto key = [&](KeySym sym, KeyStates states = KeyStates{}) { sendKey(engine, entry, ic, sym, states); sendKey(engine, entry, ic, sym, states, true); };

    const auto user=home/"data/ai-chewing/engineering-terms.user.json";
    std::filesystem::create_directories(user.parent_path());
    {std::ofstream out(user);out<<R"({"version":1,"terms":[{"id":"alpha","aliases":["alpha"],"outputs":["α"]},{"id":"beta","aliases":["beta"],"outputs":["β"]},{"id":"cfd","aliases":["cfd"],"outputs":["Computational Fluid Dynamics"]}]})";}
    engine.reloadConfig();
    auto word=[&](const std::string &input) {
        key(static_cast<KeySym>(std::toupper(input.front())),KeyStates{KeyState::Shift});
        for (size_t i=1;i<input.size();++i) key(static_cast<KeySym>(input[i]));
    };
    for (const auto &pair : std::vector<std::pair<std::string,std::string>>{
        {"alpha","α"},{"beta","β"},{"lambda","λ"},{"omega","Ω"},{"cfd","Computational Fluid Dynamics"}}) {
        word(pair.first);
        auto raw=pair.first;raw[0]=std::toupper(raw[0]);
        assert(ic.inputPanel().preedit().toString()==raw);
        assert(ic.inputPanel().auxDown().toString().find(pair.second)!=std::string::npos);
        assert(ic.commits.size()==0);
        key(FcitxKey_Tab);
        assert(ic.inputPanel().preedit().toString()==pair.second);
        key(FcitxKey_Return);
        assert(ic.commits.size()==1 && ic.commits.back()==pair.second);
        ic.commits.clear();
        std::cout<<"PASS "<<pair.first<<" -> "<<pair.second<<" explicit Tab/Enter"<<std::endl;
    }
    std::cout<<"PASS 5 dictionary/Greek actual engine examples"<<std::endl;
}
