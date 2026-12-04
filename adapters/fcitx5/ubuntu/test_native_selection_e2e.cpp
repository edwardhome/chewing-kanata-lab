// SPDX-License-Identifier: MIT
// Native candidate selection must use the module page width, not the global default.
#include "eim.h"

#include <arpa/inet.h>
#include <chewing.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodentry.h>
#include <fcitx/inputpanel.h>
#include <fcitx/candidatelist.h>
#include <algorithm>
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
    assert(argc == 2); std::cout << std::unitbuf;
    const std::filesystem::path home(argv[1]); assert(!std::filesystem::exists(home));
    std::filesystem::create_directories(home / "data");
    std::filesystem::create_directories(home / "config");
    setenv("HOME", home.c_str(), 1);
    setenv("XDG_DATA_HOME", (home / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (home / "config").c_str(), 1);
    char arg0[]="test-native-selection",arg1[]="--disable=all";char *args[]={arg0,arg1};
    Instance instance(2,args); instance.initialize();
    RawConfig global; global.setValueByPath("Behavior/DefaultPageSize","5");
    instance.globalConfig().load(global,true);
    assert(instance.globalConfig().defaultPageSize()==5);
    ChewingEngine engine(&instance); RawConfig config;
    config.setValueByPath("Layout","Default Keyboard");
    config.setValueByPath("SelectionKey","1234567890");
    config.setValueByPath("PageSize","9");
    config.setValueByPath("EnableAutoLearn","False");
    engine.setConfig(config);
    InputMethodEntry entry("ai-chewing","AI Chewing","zh_TW","ai-chewing");
    ParityTestInputContext ic(instance.inputContextManager(),"test"); ic.focusIn();
    InputContextEvent activate(&ic,EventType::InputContextFocusIn); engine.activate(entry,activate);
    auto key=[&](KeySym k){sendKey(engine,entry,ic,k);};
    for(int page=0;page<2;++page) for(int method=0;method<3;++method) {
        InputContextEvent reset(&ic,EventType::InputContextReset);engine.reset(entry,reset);ic.commits.clear();
        key(FcitxKey_g);key(FcitxKey_4);key(FcitxKey_Down);
        assert(chewing_get_candPerPage(engine.context())==9);
        for(int n=0;n<page;++n) key(FcitxKey_Page_Down);
        assert(chewing_cand_CurrentPage(engine.context())==page);
        auto list=ic.inputPanel().candidateList();assert(list && list->size()>5);
        const std::string expected=chewing_cand_string_by_index_static(engine.context(),page*9+5);
        assert(list->candidate(5).text().toString()==expected);
        if(method==0) list->candidate(5).select(&ic);
        else if(method==1) key(FcitxKey_6);
        else {for(int n=0;n<5;++n)key(FcitxKey_Right);key(FcitxKey_Return);}
        assert(ic.commits.empty());
        assert(std::string(chewing_buffer_String_static(engine.context()))==expected);
        assert(chewing_cand_TotalChoice(engine.context())==0);
        std::cout<<"PASS: page "<<page+1<<" sixth native candidate via "<<method<<" with module9/global5\n";
    }
    std::cout<<"PASS: 6 native page selection groups\n";
}
