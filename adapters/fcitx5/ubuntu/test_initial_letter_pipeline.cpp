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
    auto send=[&](KeySym sym,bool release=false,KeyStates mods=KeyStates{},uint32_t advance=20){
        KeyEvent e(&ic,Key(sym,mods),release,clock);ic.keyEvent(e);clock+=advance;
    };
    auto view=[&]{return ic.inputPanel().preedit().toString();};
    auto set=[&](const std::string&name,const std::string&value){RawConfig c;c[name]=value;addon->setConfig(c);};
    auto clear=[&]{ic.setCapabilityFlags(CapabilityFlags{});ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);ic.reset();ic.commits.clear();ChewingConfig defaults;RawConfig c;defaults.save(c);addon->setConfig(c);chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);chewing_set_ShapeMode(engine->context(),HALFSHAPE_MODE);};
    int count=0;auto pass=[&](const std::string&s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    auto letter=[&](KeySym sym=FcitxKey_S){send(sym,false,KeyStates{KeyState::Shift});};
    clear();assert(*engine->config().InitialLetterHoldDelayMs==250);set("InitialLetterHoldDelayMs","99");
    assert(*engine->config().InitialLetterHoldDelayMs==250);set("InitialLetterHoldDelayMs","1001");assert(*engine->config().InitialLetterHoldDelayMs==250);
    pass("initial letter delay defaults to 250 ms and rejects outside 100 through 1000");
    clear();letter();send(FcitxKey_S,true,KeyStates{KeyState::Shift});assert(view()=="S");pass("short Shift S remains uppercase");
    clear();letter(FcitxKey_F);send(FcitxKey_F,true,KeyStates{KeyState::Shift});assert(view()=="F");pass("short Shift F remains uppercase without F layer");
    clear();letter();clock+=250;send(FcitxKey_S,true,KeyStates{KeyState::Shift});assert(view()=="s");pass("elapsed keyup fallback lowercases without waiting for timer delivery");
    clear();letter();send(FcitxKey_S,false,KeyStates{KeyState::Shift,KeyState::Repeat});assert(view()=="S");clock+=250;
    send(FcitxKey_S,false,KeyStates{KeyState::Shift,KeyState::Repeat});assert(view()=="s");send(FcitxKey_S,false,KeyStates{KeyState::Shift,KeyState::Repeat});assert(view()=="s");
    send(FcitxKey_S,true);pass("autorepeat is consumed before and after single lowercase transformation");
    clear();letter();send(FcitxKey_Shift_L,true,KeyStates{KeyState::Shift});clock+=250;
    send(FcitxKey_s,true);assert(view()=="s");pass("Shift release preserves pending hold and lowercase keyup matches original key");
    clear();clock=0xfffffff0U;letter();clock+=250;send(FcitxKey_S,true);assert(view()=="s");clock=5000;pass("event timestamp wrap is safe");
    clear();letter();send(FcitxKey_a);clock+=300;send(FcitxKey_S,true);assert(view()=="Sa");pass("another letter cancels hold without changing uppercase prefix");
    clear();letter();send(FcitxKey_BackSpace);clock+=300;send(FcitxKey_S,true);assert(view().empty());pass("backspace cancels pending transform");
    clear();letter();send(FcitxKey_Control_L);clock+=300;send(FcitxKey_S,true);assert(view()=="S");pass("modifier shortcut cancels pending transform");
    clear();set("DefaultEnglish","True");letter();clock+=300;send(FcitxKey_S,true,KeyStates{KeyState::Shift});
    assert(ic.commits==std::vector<std::string>{"S"});pass("direct English Shift letter is not retrospectively edited");
    struct Step { std::function<void()> start; unsigned wait; std::function<void()> check; };
    std::vector<Step> steps;
    steps.push_back({[&]{clear();letter();},280,[&]{assert(view()=="s");send(FcitxKey_S,true);pass("real timer lowercases held first letter without another event");}});
    steps.push_back({[&]{clear();letter(FcitxKey_F);},280,[&]{assert(view()=="f");send(FcitxKey_F,true);assert(ic.commits.empty());pass("held Shift F lowercases letter without entering symbol layer");}});
    steps.push_back({[&]{clear();set("InitialLetterHoldDelayMs","100");set("FHoldDelayMs","900");assert(*engine->config().InitialLetterHoldDelayMs==100);letter();assert(view()=="S");},130,[&]{assert(view()=="s");send(FcitxKey_S,true);pass("initial letter timer is independent of F hold delay");}});
    steps.push_back({[&]{clear();letter();send(FcitxKey_S,true);},280,[&]{assert(view()=="S");pass("released short letter cannot be changed by stale timer");}});
    steps.push_back({[&]{clear();letter();send(FcitxKey_Shift_L,true,KeyStates{KeyState::Shift});},280,[&]{assert(view()=="s");send(FcitxKey_s,true);pass("real timer still runs when Shift was released first");}});
    steps.push_back({[&]{clear();letter();ic.reset();},280,[&]{assert(view().empty() && ic.commits.empty());pass("reset invalidates callback generation");}});
    std::string snapshot;
    steps.push_back({[&]{clear();letter();ic.focusOut();snapshot=view();},280,[&]{assert(view()==snapshot);pass("focus loss prevents timer edits in old context");}});
    steps.push_back({[&]{clear();letter();ic.setCapabilityFlags(CapabilityFlag::Password);snapshot=view();},280,[&]{assert(view()==snapshot);pass("sensitive capability change cancels timer");}});
    steps.push_back({[&]{clear();letter();set("InitialLetterHoldDelayMs","100");},280,[&]{assert(view()=="S");pass("configuration reload cancels timer without rewriting text");}});
    steps.push_back({[&]{clear();set("InitialLetterHoldDelayMs","100");letter();ic.reset();set("InitialLetterHoldDelayMs","300");letter(FcitxKey_T);},150,[&]{assert(view()=="T");pass("old generation cannot transform new composition");}});
    steps.push_back({[]{},190,[&]{assert(view()=="t");send(FcitxKey_T,true);pass("new generation transforms only its own held letter");}});
    steps.push_back({[&]{clear();set("InitialLetterHoldDelayMs","900");send(FcitxKey_f);},180,[&]{clock+=200;send(FcitxKey_2);send(FcitxKey_f,true);assert(ic.commits==std::vector<std::string>{"@"});pass("ordinary F symbol timer remains independent");}});
    size_t index=0;std::unique_ptr<EventSourceTime> timer;
    std::function<void()> run;
    run=[&]{
        if(index==steps.size()){std::cout<<"TOTAL "<<count<<" initial letter cases"<<std::endl;instance.eventLoop().exit();return;}
        steps[index].start();
        timer=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+steps[index].wait*1000ULL,1000ULL,
            [&](EventSourceTime*,uint64_t){steps[index].check();++index;run();return false;});
    };run();instance.eventLoop().exec();
}
