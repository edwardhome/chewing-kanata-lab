// SPDX-License-Identifier: MIT
// Load the real addon into Fcitx and exercise its actual hotkey event pipeline.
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
    char a0[]="test-double-shift", a1[]="--disable=all", a2[]="--enable=ai-chewing,keyboard";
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
    auto send=[&](TestIC &target,KeySym sym,uint32_t time,bool release=false,KeyStates mods=KeyStates()) {
        KeyEvent e(&target,Key(sym,mods),release,time);
        target.keyEvent(e); // InputContext -> Instance::postEvent -> registered phases.
        return std::pair<bool,bool>{e.filtered(),e.accepted()};
    };
    auto key=[&](KeySym sym,uint32_t time,bool release=false,KeyStates mods=KeyStates()){
        return send(ic,sym,time,release,mods);
    };
    auto tap=[&](uint32_t t,KeySym sym=FcitxKey_Shift_L){
        auto down=key(sym,t); auto up=key(sym,t?t+25:0,true,KeyStates{KeyState::Shift});
        assert(down.first && !down.second && up.first && !up.second);
    };
    auto mode=[&]{return chewing_get_ChiEngMode(engine->context());};
    auto active=[&]{assert(instance.inputMethodEngine(&ic)==engine);assert(instance.inputMethod(&ic)=="ai-chewing");};
    auto clear=[&]{
        other.focusOut(); ic.focusIn();
        instance.setCurrentInputMethod(&ic,"ai-chewing",false);
        ic.reset(); ic.commits.clear(); ic.setCapabilityFlags(CapabilityFlags{});
        chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    };
    int count=0;
    auto pass=[&](const char *s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    clear();
    assert(instance.globalConfig().altTriggerKeys().at(0).check(FcitxKey_Shift_L));
    tap(1000); active(); assert(mode()==CHINESE_MODE); pass("single Shift keeps engine active");
    tap(1100); active(); assert(mode()==SYMBOL_MODE); pass("double left Shift enters internal English");
    assert(engine->subModeLabel(*instance.inputMethodEntry(&ic),ic)=="EN");
    assert(ic.inputPanel().auxUp().toString()=="EN"); pass("standard Fcitx mode information is EN");
    tap(1200); assert(mode()==SYMBOL_MODE); tap(1300); assert(mode()==CHINESE_MODE);
    pass("three taps do not toggle twice; fourth completes next pair");
    clear();tap(2000,FcitxKey_Shift_R);tap(2100,FcitxKey_Shift_R);
    assert(mode()==SYMBOL_MODE);active();pass("double right Shift");
    clear();tap(3000,FcitxKey_Shift_L);tap(3100,FcitxKey_Shift_R);
    assert(mode()==SYMBOL_MODE);pass("sequential opposite Shift taps");
    clear();tap(4000);tap(4500);assert(mode()==CHINESE_MODE);pass("expired pair does not toggle");
    clear();key(FcitxKey_Shift_L,5000);key(FcitxKey_Shift_L,5500,true,KeyStates{KeyState::Shift});
    tap(5600);assert(mode()==CHINESE_MODE);pass("long hold is not tap");
    clear();key(FcitxKey_Shift_L,6000);key(FcitxKey_Shift_L,6020,false,KeyStates{KeyState::Repeat});
    key(FcitxKey_Shift_L,6050,true,KeyStates{KeyState::Shift});tap(6100);
    assert(mode()==CHINESE_MODE);pass("autorepeat invalidates gesture");
    clear();key(FcitxKey_Shift_L,7000);key(FcitxKey_Shift_R,7020,false,KeyStates{KeyState::Shift});
    key(FcitxKey_Shift_R,7040,true,KeyStates{KeyState::Shift});key(FcitxKey_Shift_L,7060,true);
    tap(7100);assert(mode()==CHINESE_MODE);pass("overlapping Shift keys are not double tap");
    clear();tap(8000);auto selection=key(FcitxKey_Left,8050,false,KeyStates{KeyState::Shift});
    assert(!selection.first && !selection.second);
    tap(8100);assert(mode()==CHINESE_MODE);active();pass("Shift selection breaks tap chain");
    clear();key(FcitxKey_Shift_L,9000);key(FcitxKey_F,9020,false,KeyStates{KeyState::Shift});
    key(FcitxKey_F,9040,true,KeyStates{KeyState::Shift});key(FcitxKey_Shift_L,9060,true);
    assert(ic.inputPanel().preedit().toString()=="F");tap(9100);assert(mode()==CHINESE_MODE);
    pass("Shift F remains uppercase without entering symbol layer");
    clear();tap(10000);key(FcitxKey_Control_L,10040);key(FcitxKey_Control_L,10050,true);
    tap(10100);assert(mode()==CHINESE_MODE);pass("intervening modifier cancels pair");
    clear();tap(11000);ic.focusOut();ic.focusIn();tap(11100);
    assert(mode()==CHINESE_MODE);pass("focus loss cancels first tap");
    clear();tap(12000);ic.reset();tap(12100);
    assert(mode()==CHINESE_MODE);pass("reset cancels first tap");
    clear();tap(13000);ic.focusOut();other.focusIn();instance.setCurrentInputMethod(&other,"ai-chewing",false);
    send(other,FcitxKey_Shift_L,13100);send(other,FcitxKey_Shift_L,13125,true,KeyStates{KeyState::Shift});
    assert(mode()==CHINESE_MODE);pass("other context cannot complete first context tap");
    clear();tap(14000);instance.setCurrentInputMethod(&ic,"keyboard-us",false);
    instance.setCurrentInputMethod(&ic,"ai-chewing",false);tap(14100);
    assert(mode()==CHINESE_MODE);pass("input method switch cancels first tap");
    clear();key(FcitxKey_f,15000);key(FcitxKey_f,15025,true);
    auto before=std::string(chewing_bopomofo_String_static(engine->context()));
    assert(before=="ㄑ");tap(15100);tap(15200);
    assert(mode()==CHINESE_MODE);assert(std::string(chewing_bopomofo_String_static(engine->context()))==before);
    assert(ic.commits.empty());pass("incomplete phonetic text is preserved; mode change deferred");
    clear();tap(0);tap(0);assert(mode()==SYMBOL_MODE);pass("zero event timestamps use monotonic fallback");
    clear();tap(0);tap(16000);assert(mode()==CHINESE_MODE);pass("clock source change cancels pair");
    clear();tap(16500);ic.setCapabilityFlags(CapabilityFlag::Password);
    auto sensitive=key(FcitxKey_Shift_R,16550);
    assert(!sensitive.first && !sensitive.second);
    key(FcitxKey_Shift_R,16575,true,KeyStates{KeyState::Shift});
    ic.setCapabilityFlags(CapabilityFlags{});tap(16600);
    assert(mode()==CHINESE_MODE);active();pass("password context bypasses gesture and clears pending tap");
    clear();key(FcitxKey_A,16650,false,KeyStates{KeyState::Shift});key(FcitxKey_b,16660);
    auto asciiBefore=ic.inputPanel().preedit().toString();
    assert(asciiBefore=="Ab");tap(16700);tap(16800);
    assert(ic.inputPanel().preedit().toString()==asciiBefore && ic.commits.empty());
    assert(mode()==CHINESE_MODE);pass("ASCII composition is preserved by rejected mode toggle");
    clear();
    for (auto sym : {FcitxKey_s,FcitxKey_u,FcitxKey_3}) key(sym,16900);
    auto chineseBefore=ic.inputPanel().preedit().toString();
    assert(!chineseBefore.empty() && chewing_buffer_Check(engine->context()));
    tap(16910);tap(16970);
    assert(ic.inputPanel().preedit().toString()==chineseBefore && ic.commits.empty());
    assert(mode()==CHINESE_MODE);pass("completed Chinese composition is preserved by rejected mode toggle");
    clear();tap(0xfffffff0U);tap(0x00000070U);
    assert(mode()==SYMBOL_MODE);pass("event timestamp wrap preserves interval");
    clear();tap(16980);RawConfig reload;reload["EnableDoubleShift"]="True";addon->setConfig(reload);
    tap(16990);assert(mode()==CHINESE_MODE);pass("config change cancels pending pair");
    clear();tap(17000);tap(17100);assert(mode()==SYMBOL_MODE);
    auto englishSelection=key(FcitxKey_Right,17200,false,KeyStates{KeyState::Shift});
    assert(!englishSelection.first && !englishSelection.second);active();
    pass("internal English Shift Right reaches client selection");
    key(FcitxKey_f,17300);key(FcitxKey_f,17325,true);
    assert(ic.commits==std::vector<std::string>{"f"});ic.commits.clear();
    pass("internal English short F restores lowercase f exactly once");
    auto upper=key(FcitxKey_F,17400,false,KeyStates{KeyState::Shift});
    key(FcitxKey_F,17425,true,KeyStates{KeyState::Shift});
    assert(ic.commits==std::vector<std::string>{"F"});ic.commits.clear();
    assert(ic.inputPanel().preedit().empty());active();
    pass("internal English Shift F remains uppercase");
    key(FcitxKey_f,18000);
    auto stop=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+180000,0,
        [&](EventSourceTime*,uint64_t){
    key(FcitxKey_2,18200);key(FcitxKey_f,18225,true);
    assert(ic.commits==std::vector<std::string>{"@"});active();
    pass("internal English F hold inserts symbol and releases cleanly");
    tap(19000);tap(19100);assert(mode()==CHINESE_MODE);active();
    key(FcitxKey_f,19200);key(FcitxKey_2,19230);key(FcitxKey_f,19250,true);
    assert(ic.commits==std::vector<std::string>({"@","@"}));
    pass("switch back retains Chinese early F chord");
    clear();RawConfig cfg;cfg["EnableDoubleShift"]="False";addon->setConfig(cfg);
    key(FcitxKey_Shift_L,20000);key(FcitxKey_Shift_L,20025,true,KeyStates{KeyState::Shift});
    assert(instance.inputMethod(&ic)=="keyboard-us");pass("disabled feature restores Fcitx native single Shift");
    key(FcitxKey_Shift_L,20100);key(FcitxKey_Shift_L,20125,true,KeyStates{KeyState::Shift});
    assert(instance.inputMethod(&ic)=="ai-chewing");pass("keyboard context keeps native Shift behavior");
    std::cout<<"TOTAL "<<count<<" pipeline cases"<<std::endl;
    instance.eventLoop().exit();return false;});
    instance.eventLoop().exec();
}
