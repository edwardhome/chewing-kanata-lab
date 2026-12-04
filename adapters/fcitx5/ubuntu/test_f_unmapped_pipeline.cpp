// SPDX-License-Identifier: MIT
// Load the real addon and verify standard/ETen configuration through Fcitx events.
#include "eim.h"
#include <fcitx/addonmanager.h>
#include <fcitx/addonfactory.h>
#include <fcitx/addonloader.h>
#include <fcitx/globalconfig.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodmanager.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>
#include <fcitx-utils/misc.h>
#include <cassert>
#include <functional>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <thread>
#include <vector>

using namespace fcitx;
namespace testfs = std::filesystem;
struct TestIC final : InputContext {
    TestIC(InputContextManager &m, std::string name) : InputContext(m, name) { created(); }
    ~TestIC() override { destroy(); }
    const char *frontend() const override { return "test"; }
    std::vector<std::string> commits;
    std::vector<Key> forwards;
    void commitStringImpl(const std::string &s) override { commits.push_back(s); }
    void deleteSurroundingTextImpl(int, unsigned int) override {}
    void forwardKeyImpl(const ForwardKeyEvent &e) override { forwards.push_back(e.key()); }
    void updatePreeditImpl() override {}
};
// Ubuntu links keyboard statically into /usr/bin/fcitx5, not libFcitx5Core.
// A no-op keyboard fixture supplies the native inactive target; switching and
// modifier hotkey matching are still the real Fcitx Instance implementation.
struct KeyboardFixture final : InputMethodEngine {
    std::vector<InputMethodEntry> listInputMethods() override {
        std::vector<InputMethodEntry> entries;
        entries.emplace_back("keyboard-us", "Keyboard", "en", "keyboard");
        return entries;
    }
    void keyEvent(const InputMethodEntry &, KeyEvent &) override {}
};
struct KeyboardFactory final : AddonFactory {
    AddonInstance *create(AddonManager *) override { return new KeyboardFixture; }
};
void write(const testfs::path &p, const std::string &s) {
    testfs::create_directories(p.parent_path()); std::ofstream(p) << s;
}
int main(int argc, char **argv) {
    assert(argc == 3);
    testfs::path home=testfs::absolute(argv[1]), module=testfs::absolute(argv[2]);
    // Never run against an existing home or user's input context.
    assert(!testfs::exists(home));
    testfs::create_directories(home/"config/fcitx5");
    testfs::create_directories(home/"data/fcitx5");
    setenv("HOME",home.c_str(),1);
    setenv("XDG_CONFIG_HOME",(home/"config").c_str(),1);
    setenv("XDG_DATA_HOME",(home/"data").c_str(),1);
    setenv("XDG_CONFIG_DIRS",(home/"empty-config").c_str(),1);
    unsetenv("DBUS_SESSION_BUS_ADDRESS"); unsetenv("DISPLAY"); unsetenv("WAYLAND_DISPLAY");
    write(home/"data/fcitx5/addon/ai-chewing.conf",
          "[Addon]\nName=AI Chewing\nCategory=InputMethod\nType=SharedLibrary\nOnDemand=True\nLibrary="+module.string()+"\n");
    write(home/"data/fcitx5/inputmethod/ai-chewing.conf",
          "[InputMethod]\nName=AI Chewing\nLabel=酷\nLangCode=zh_TW\nAddon=ai-chewing\n");
    write(home/"config/fcitx5/profile",
          "[Groups/0]\nName=Test\nDefault Layout=us\nDefaultIM=ai-chewing\n\n"
          "[Groups/0/Items/0]\nName=keyboard-us\nLayout=\n\n"
          "[Groups/0/Items/1]\nName=ai-chewing\nLayout=\n\n[GroupOrder]\n0=Test\n");
    write(home/"config/fcitx5/config",
          "[Hotkey/AltTriggerKeys]\n0=Shift_L\n\n[Behavior]\nActiveByDefault=True\n"
          "ShareInputState=No\nShowInputMethodInformation=True\nCompactInputMethodInformation=True\n");
    char a0[]="test-layout", a1[]="--disable=all", a2[]="--enable=ai-chewing,keyboard";
    char *args[]={a0,a1,a2};
    Instance instance(3,args);
    KeyboardFactory keyboard;
    StaticAddonRegistry registry{{"keyboard",&keyboard}};
    instance.addonManager().registerDefaultLoader(&registry);
    instance.initialize();
    auto *addon=instance.addonManager().addon("ai-chewing",true);
    auto *engine=static_cast<ChewingEngine*>(addon);
    assert(engine);
    TestIC ic(instance.inputContextManager(),"test-one");


    ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);
    uint32_t clock=1000;
    auto send=[&](KeySym sym,bool release=false,KeyStates mods=KeyStates{}){
        KeyEvent e(&ic,Key(sym,mods),release,clock);ic.keyEvent(e);clock+=20;
        return std::pair<bool,bool>{e.filtered(),e.accepted()};
    };
    auto key=[&](KeySym sym){send(sym);send(sym,true);};
    auto reading=[&]{return std::string(chewing_bopomofo_String_static(engine->context()));};
    auto commits=[&]{std::string result;for(const auto&s:ic.commits)result+=s;return result;};
    auto clear=[&](bool english=false,const std::string &mapping="{\"74\":\"\"}"){
        ic.reset();ic.commits.clear();write(home/"config/ai-chewing/f-layer.json",mapping);addon->reloadConfig();
        chewing_set_ChiEngMode(engine->context(),english?SYMBOL_MODE:CHINESE_MODE);
    };
    auto begin=[&]{send(FcitxKey_f);};
    int count=0;auto pass=[&](const std::string&s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    clear(true);begin();key(FcitxKey_j);send(FcitxKey_f,true);
    assert(commits()=="fj");pass("empty mapping before deadline remains ordinary English typing");
    struct Step {std::function<void()> start;std::function<void()> check;};
    std::vector<Step> steps;
    steps.push_back({[&]{clear(true);begin();},[&]{key(FcitxKey_j);assert(commits()=="fj");send(FcitxKey_f,true);assert(commits()=="fj");pass("empty mapping after hold restores f then original English j exactly once");}});
    steps.push_back({[&]{clear();begin();},[&]{key(FcitxKey_j);assert(reading()=="ㄑㄨ");send(FcitxKey_f,true);assert(reading()=="ㄑㄨ");pass("empty mapping after hold preserves native standard phonetics");}});
    steps.push_back({[&]{clear();key(FcitxKey_f);assert(reading()=="ㄑ");begin();},[&]{key(FcitxKey_j);assert(reading()=="ㄑㄨ");send(FcitxKey_f,true);assert(reading()=="ㄑㄨ");pass("borrowed isolated reading is reused without duplicate F on unmapped key");}});
    steps.push_back({[&]{clear();begin();},[&]{key(FcitxKey_2);key(FcitxKey_j);assert(commits()=="@" && reading()=="ㄨ");send(FcitxKey_f,true);assert(commits()=="@" && reading()=="ㄨ");pass("used layer commits symbols and resumes original key without replaying F");}});
    steps.push_back({[&]{clear();begin();},[&]{key(FcitxKey_2);key(FcitxKey_BackSpace);key(FcitxKey_j);assert(commits().empty() && reading()=="ㄨ");send(FcitxKey_f,true);assert(reading()=="ㄨ");pass("used then emptied layer never resurrects F before original key");}});
    steps.push_back({[&]{clear();begin();},[&]{key(FcitxKey_2);key(FcitxKey_Return);key(FcitxKey_j);assert(commits()=="@" && reading()=="ㄨ");send(FcitxKey_f,true);assert(reading()=="ㄨ");pass("Enter-cleared used history is preserved before original key");}});
    steps.push_back({[&]{clear(true,"{}");begin();},[&]{key(FcitxKey_t);assert(commits()=="ft");send(FcitxKey_f,true);pass("default-unmapped T resumes ordinary English typing");}});
    steps.push_back({[&]{clear(true,"{\"32\":\"\"}");begin();},[&]{key(FcitxKey_space);assert(commits()=="f ");send(FcitxKey_f,true);pass("empty Space mapping sends original space instead of zero");}});
    steps.push_back({[&]{clear(false,"{\"27\":\"\"}");begin();},[&]{key(FcitxKey_Escape);assert(reading().empty() && commits().empty());send(FcitxKey_f,true);assert(reading().empty());pass("empty Escape mapping performs native cancellation without replay on later release");}});
    steps.push_back({[&]{clear();begin();},[&]{key(FcitxKey_BackSpace);assert(reading().empty());send(FcitxKey_f,true);assert(reading().empty());pass("Backspace on unused layer resolves F then performs native backspace");}});
    steps.push_back({[&]{clear(true);begin();},[&]{key(FcitxKey_j);send(FcitxKey_f,false,KeyStates{KeyState::Repeat});assert(commits()=="fj");send(FcitxKey_f,true);key(FcitxKey_f);assert(commits()=="fjf");pass("original-key handoff consumes held F repeat and releases ownership for next gesture");}});
    steps.push_back({[&]{clear(true);begin();write(home/"config/ai-chewing/f-layer.json","{\"74\":\"λ\"}");addon->reloadConfig();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);},[&]{key(FcitxKey_j);send(FcitxKey_f,true);assert(commits()=="fj");pass("empty mapping snapshot stays immutable after configuration reload");}});
    steps.push_back({[&]{clear(true,"{\"74\":\"λ\"}");begin();},[&]{key(FcitxKey_j);send(FcitxKey_f,true);assert(commits()=="λ");pass("next gesture uses newly mapped symbol");}});
    steps.push_back({[&]{clear(true);begin();},[&]{auto result=send(FcitxKey_F1);assert(!result.first && !result.second);assert(commits()=="f");send(FcitxKey_F1,true);send(FcitxKey_f,true);assert(commits()=="f");pass("unmapped function key is forwarded after one F restoration");}});
    size_t index=0;std::vector<std::unique_ptr<EventSourceTime>> timers;std::function<void()> run;
    run=[&]{if(index==steps.size()){std::cout<<"TOTAL "<<count<<" unmapped F cases"<<std::endl;instance.eventLoop().exit();return;}
        steps[index].start();timers.push_back(instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+180000,0,
            [&](EventSourceTime*,uint64_t){clock+=200;steps[index].check();++index;run();return false;}));};
    run();instance.eventLoop().exec();
}
