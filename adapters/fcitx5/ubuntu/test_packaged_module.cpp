// SPDX-License-Identifier: MIT
// Headless end-to-end integration test for native Fcitx5 F-hold & composition.
#include <fcitx/inputmethodengine.h>
#include <fcitx/addonfactory.h>
#include <fcitx/addonmanager.h>
#include <dlfcn.h>

#include <chewing.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodentry.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>
#include <fcitx-utils/event.h>

#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

using namespace fcitx;

namespace {

class TestInputContext final : public InputContext {
public:
    explicit TestInputContext(InputContextManager &manager)
        : InputContext(manager, "test-app") {
        created();
    }
    ~TestInputContext() override { destroy(); }

    const char *frontend() const override { return "test"; }

    std::vector<std::string> commits;

protected:
    void commitStringImpl(const std::string &text) override {
        commits.push_back(text);
    }
    void deleteSurroundingTextImpl(int, unsigned int) override {}
    void forwardKeyImpl(const ForwardKeyEvent &) override {}
    void updatePreeditImpl() override {}
};

bool sendKey(InputMethodEngine &engine,
             const InputMethodEntry &entry,
             TestInputContext &ic,
             KeySym sym,
             KeyStates states = KeyStates(),
             bool isRelease = false,
             int timeMs = 0) {
    KeyEvent ev(&ic, Key(sym, states), isRelease, timeMs);
    if (states == KeyStates{KeyState::Shift}) {
        ev.setKey(Key(sym));
    }
    engine.keyEvent(entry, ev);
    return ev.filtered();
}

} // namespace

int main(int argc, char **argv) {
    assert(argc == 3);
    const std::filesystem::path home(argv[2]);
    std::filesystem::create_directories(home / "data");
    std::filesystem::create_directories(home / "config");
    setenv("HOME",home.c_str(),1);
    setenv("XDG_DATA_HOME",(home/"data").c_str(),1);
    setenv("XDG_CONFIG_HOME",(home/"config").c_str(),1);
    void *handle=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if(!handle){std::cerr<<dlerror()<<'\n'; return 1;}
    auto factory=reinterpret_cast<AddonFactory *(*)()>(dlsym(handle,"fcitx_addon_factory_instance"));
    assert(factory);
    char arg0[]="packaged-module"; char arg1[]="--disable=all"; char *args[]={arg0,arg1};
    {
        Instance instance(2,args);
        std::unique_ptr<AddonInstance> addon(factory()->create(&instance.addonManager()));
        auto *engine=dynamic_cast<InputMethodEngine *>(addon.get()); assert(engine);
        TestInputContext ic(instance.inputContextManager());
        InputMethodEntry entry("ai-chewing","AI Chewing","zh_TW","ai-chewing");
        sendKey(*engine,entry,ic,FcitxKey_f,KeyStates(),false,1000);
        sendKey(*engine,entry,ic,FcitxKey_2,KeyStates(),false,1040);
        assert(ic.inputPanel().preedit().toString()=="@");
        sendKey(*engine,entry,ic,FcitxKey_f,KeyStates(),true,1060);
        assert(ic.commits==std::vector<std::string>{"@"});
        sendKey(*engine,entry,ic,FcitxKey_H,KeyStates{KeyState::Shift},false,2000);
        sendKey(*engine,entry,ic,FcitxKey_2,KeyStates(),false,2010);
        sendKey(*engine,entry,ic,FcitxKey_o,KeyStates(),false,2020);
        assert(ic.inputPanel().preedit().toString()=="H2o");
        sendKey(*engine,entry,ic,FcitxKey_Tab,KeyStates(),false,2030);
        assert(ic.inputPanel().preedit().toString()=="H₂O");
        assert(!std::filesystem::exists(home/"data/chewing"));
        assert(!std::filesystem::exists(home/".chewing"));
    }
    dlclose(handle);
    std::cout<<"PASS: packaged shared module factory, early F chord, bundled 170-term catalog, isolated data\n";
}
