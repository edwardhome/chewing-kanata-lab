// SPDX-License-Identifier: MIT
// Load the real addon and verify F gestures during Shift-English composition.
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
    TestIC other(instance.inputContextManager(),"test-two");



    ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);
    uint32_t clock=1000;
    auto send=[&](KeySym sym,bool release=false,KeyStates mods=KeyStates{}){
        KeyEvent e(&ic,Key(sym,mods),release,clock);ic.keyEvent(e);clock+=20;
        return std::pair<bool,bool>{e.filtered(),e.accepted()};
    };
    auto key=[&](KeySym sym){send(sym);send(sym,true);};
    auto view=[&]{return ic.inputPanel().preedit().toString();};
    auto reading=[&]{return std::string(chewing_bopomofo_String_static(engine->context()));};
    auto commits=[&]{std::string s;for(const auto &part:ic.commits)s+=part;return s;};
    auto clear=[&](const std::string &mapping="{}"){
        ic.setCapabilityFlags(CapabilityFlags{});ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);
        ic.reset();ic.commits.clear();write(home/"config/ai-chewing/f-layer.json",mapping);
        addon->reloadConfig();chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    };
    auto english=[&]{
        send(FcitxKey_H,false,KeyStates{KeyState::Shift});
        send(FcitxKey_H,true,KeyStates{KeyState::Shift});
        send(FcitxKey_Shift_L,true);
        assert(view()=="H");
    };
    int count=0;auto pass=[&](const std::string&s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    clear();english();send(FcitxKey_f);assert(view()=="Hf");send(FcitxKey_f,true);
    assert(view()=="Hf" && reading().empty() && commits().empty());pass("short F remains English with reversible lowercase preview");
    clear();english();send(FcitxKey_f);key(FcitxKey_2);send(FcitxKey_f,true);
    assert(view()=="Hf2" && reading().empty() && commits().empty());pass("fast F combination before deadline is ordinary English");
    clear();english();send(FcitxKey_F,false,KeyStates{KeyState::Shift});send(FcitxKey_F,true,KeyStates{KeyState::Shift});
    assert(view()=="HF");pass("Shift F retains uppercase priority in English composition");

    struct Step {std::function<void()> start;std::function<void()> check;};
    std::vector<Step> steps;
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        assert(view()=="H");key(FcitxKey_2);key(FcitxKey_j);assert(view()=="H@5");
        send(FcitxKey_f,true);assert(view()=="H@5" && commits().empty() && reading().empty());
        key(FcitxKey_Return);assert(commits()=="H@5");pass("held F symbols stay after English prefix and commit only on Enter");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        send(FcitxKey_f,true);assert(view()=="Hf");pass("unused held F restores f once inside English composition");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        key(FcitxKey_2);key(FcitxKey_BackSpace);key(FcitxKey_BackSpace);
        assert(view()=="H");send(FcitxKey_f,true);assert(view()=="H" && commits().empty());
        pass("used then emptied F layer does not restore f or delete preceding English");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        key(FcitxKey_BackSpace);assert(view()=="H");send(FcitxKey_f,true);assert(view()=="Hf");
        pass("Backspace on unused English F layer preserves base and unused release");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        key(FcitxKey_t);send(FcitxKey_f,true);assert(view()=="Hft" && reading().empty());
        pass("unmapped key resumes English typing after restoring unused f");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        key(FcitxKey_2);key(FcitxKey_t);send(FcitxKey_f,true);
        assert(view()=="H@t" && reading().empty() && commits().empty());
        pass("used F layer resumes original unmapped key in same English composition");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        key(FcitxKey_2);key(FcitxKey_Return);assert(view()=="H@" && commits().empty());
        key(FcitxKey_j);send(FcitxKey_f,true);assert(view()=="H@5");pass("Enter within F gesture finalizes symbols without committing English prefix");
    }});
    steps.push_back({[&]{clear("{\"74\":\"λ\"}");english();send(FcitxKey_f);},[&]{
        key(FcitxKey_j);send(FcitxKey_f,true);assert(view()=="Hλ");
        key(FcitxKey_BackSpace);assert(view()=="H");key(FcitxKey_Return);assert(commits()=="H");
        pass("custom Unicode F symbol remains editable as one complete character");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);},[&]{
        key(FcitxKey_b);send(FcitxKey_f,true);assert(view()=="H°");key(FcitxKey_BackSpace);assert(view()=="H");
        pass("default degree symbol can be deleted without invalid UTF-8");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);send(FcitxKey_Control_L,false,KeyStates{KeyState::Ctrl});},[&]{
        send(FcitxKey_f,true);assert(view()=="H" && commits().empty());pass("modifier cancellation never replays F into English");
    }});
    steps.push_back({[&]{clear();english();send(FcitxKey_f);ic.reset();},[&]{
        send(FcitxKey_f,true);assert(view().empty() && commits().empty());pass("reset cancels pending English F timer and replay");
    }});
    steps.push_back({[&]{
        clear();send(FcitxKey_S,false,KeyStates{KeyState::Shift});send(FcitxKey_S,true,KeyStates{KeyState::Shift});
        key(FcitxKey_i);key(FcitxKey_o);key(FcitxKey_2);key(FcitxKey_Tab);send(FcitxKey_f);
    },[&]{
        key(FcitxKey_r);send(FcitxKey_f,true);assert(view()=="Sio2+" && commits().empty());
        pass("F gesture appends to original English text instead of accepting candidate preview");
    }});
    steps.push_back({[&]{clear();english();for(int i=0;i<254;++i)key(FcitxKey_a);send(FcitxKey_f);},[&]{
        key(FcitxKey_2);key(FcitxKey_j);send(FcitxKey_f,true);
        assert(view()==std::string("H")+std::string(254,'a')+"@" && commits().empty());
        pass("combined English and F buffer respects composition length without losing output");
    }});
    steps.push_back({[&]{
        clear();english();send(FcitxKey_f);ic.focusOut();other.focusIn();
        instance.setCurrentInputMethod(&other,"ai-chewing",false);other.commits.clear();
    },[&]{
        KeyEvent release(&other,Key(FcitxKey_f),true,clock);other.keyEvent(release);
        assert(other.commits.empty() && other.inputPanel().preedit().toString().empty());
        other.focusOut();pass("focus change never replays F or English prefix into another input context");
    }});
    steps.push_back({[&]{clear();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);send(FcitxKey_f);},[&]{
        key(FcitxKey_2);send(FcitxKey_f,true);assert(commits()=="@");pass("direct English F hold remains available");
    }});
    size_t index=0;std::vector<std::unique_ptr<EventSourceTime>> timers;std::function<void()> run;
    run=[&]{if(index==steps.size()){std::cout<<"TOTAL "<<count<<" ASCII F cases"<<std::endl;instance.eventLoop().exit();return;}
        steps[index].start();timers.push_back(instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+190000,1000,
            [&](EventSourceTime*,uint64_t){clock+=200;steps[index].check();++index;run();return false;}));};
    run();instance.eventLoop().exec();
}
