// SPDX-License-Identifier: MIT
// Exercise real addon configuration updates through Fcitx key and focus events.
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

    auto mode=[&]{return chewing_get_ChiEngMode(engine->context());};
    auto shape=[&]{return chewing_get_ShapeMode(engine->context());};
    auto apply=[&]{RawConfig c;engine->config().save(c);addon->setConfig(c);};
    auto tap=[&]{send(FcitxKey_Shift_L);send(FcitxKey_Shift_L,true,KeyStates{KeyState::Shift});};
    auto toggle=[&]{tap();tap();};
    auto key=[&](KeySym sym,KeyStates mods=KeyStates{}){send(sym,false,mods);send(sym,true,mods);};
    auto text=[&](const std::string&s){for(char c:s)key(static_cast<KeySym>(c));};
    int count=0;auto pass=[&](const std::string&s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    assert(mode()==CHINESE_MODE && shape()==HALFSHAPE_MODE);
    pass("fresh engine applies startup defaults");
    toggle();assert(mode()==SYMBOL_MODE);apply();assert(mode()==SYMBOL_MODE);
    pass("identical full setConfig preserves manual English");
    set("EnableFullwidthToggleKey","True");assert(mode()==SYMBOL_MODE);
    key(FcitxKey_space,KeyStates{KeyState::Shift});assert(shape()==FULLSHAPE_MODE);
    apply();assert(shape()==FULLSHAPE_MODE && mode()==SYMBOL_MODE);
    pass("unrelated settings preserve manual fullwidth and English");
    write(home/"config/ai-chewing/f-layer.json","{\"74\":\"!\"}");apply();
    assert(mode()==SYMBOL_MODE && shape()==FULLSHAPE_MODE);text("a");
    assert(ic.commits==std::vector<std::string>{"ａ"});
    pass("F mapping reload retains current typing behavior");
    addon->reloadConfig();assert(mode()==SYMBOL_MODE && shape()==FULLSHAPE_MODE);
    pass("disk reload with unchanged defaults preserves both modes");
    set("DefaultEnglish","True");assert(mode()==SYMBOL_MODE);
    set("DefaultEnglish","False");assert(mode()==CHINESE_MODE);
    set("DefaultFullSpace","True");set("DefaultFullSpace","False");assert(shape()==HALFSHAPE_MODE);
    pass("changed idle defaults apply safely");
    ic.commits.clear();text("hk4g4");assert(view()=="測試");auto original=view();
    apply();assert(view()==original && ic.commits.empty() && mode()==CHINESE_MODE);
    pass("identical Apply preserves composed Chinese without committing");
    set("PageSize","8");assert(view()==original && ic.commits.empty());
    pass("other native settings preserve composed Chinese");
    set("DefaultEnglish","True");set("DefaultFullSpace","True");
    assert(view()==original && ic.commits.empty() && mode()==CHINESE_MODE && shape()==HALFSHAPE_MODE);
    pass("changed defaults never change mode or shape under composition");
    key(FcitxKey_Return);assert(ic.commits==std::vector<std::string>{"測試"});
    apply();assert(mode()==CHINESE_MODE && shape()==HALFSHAPE_MODE);
    pass("deferred defaults do not replay after composition is committed");
    set("DefaultEnglish","False");set("DefaultFullSpace","False");
    ic.commits.clear();text("h");original=view();assert(!original.empty());
    set("DefaultEnglish","True");apply();assert(view()==original && mode()==CHINESE_MODE && ic.commits.empty());
    pass("incomplete Bopomofo reading survives changed defaults and Apply");
    ic.reset();set("DefaultEnglish","False");
    send(FcitxKey_S,false,KeyStates{KeyState::Shift});assert(view()=="S");
    apply();clock+=300;send(FcitxKey_S,true,KeyStates{KeyState::Shift});assert(view()=="S");
    pass("Apply cancels initial letter hold without editing its uppercase preview");
    addon->reloadConfig();assert(view()=="S");ic.reset();
    pass("disk reload also preserves ASCII composition");
    tap();apply();tap();assert(mode()==CHINESE_MODE);
    pass("Apply cancels double Shift gesture without a stale toggle");
    clock+=1000;tap();addon->reloadConfig();tap();assert(mode()==CHINESE_MODE);
    pass("disk reload cancels double Shift gesture without a stale toggle");
    clock+=1000;
    set("EnableAppInputRules","True");
    auto rules=[&](const std::string&m){write(home/"config/ai-chewing/app-rules.json",
        "{\"version\":1,\"rules\":[{\"app_id\":\"test-one\",\"display_name\":\"Test\",\"mode\":\""+m+"\"}]}");apply();};
    TestIC other(instance.inputContextManager(),"other-app");
    auto visit=[&]{ic.focusOut();other.focusIn();instance.setCurrentInputMethod(&other,"ai-chewing",false);
        other.focusOut();ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);};
    rules("english");assert(mode()==CHINESE_MODE);visit();assert(mode()==SYMBOL_MODE);
    pass("new APP default waits for next visit");
    toggle();assert(mode()==CHINESE_MODE);apply();assert(mode()==CHINESE_MODE);
    rules("bopomofo");assert(mode()==CHINESE_MODE);rules("english");assert(mode()==CHINESE_MODE);
    pass("APP rule saves preserve current visit manual override");
    visit();assert(mode()==SYMBOL_MODE);
    pass("next APP visit adopts saved default");
    toggle();text("hk4g4");original=view();rules("english");
    assert(view()==original && mode()==CHINESE_MODE && ic.commits.empty());
    pass("APP rule Apply preserves composed text and mode");
    ic.reset();ic.commits.clear();
    send(FcitxKey_f);original=view();set("DefaultEnglish","True");set("DefaultFullSpace","True");
    assert(view()==original && mode()==CHINESE_MODE && shape()==HALFSHAPE_MODE);
    send(FcitxKey_f,true);assert(!view().empty());
    pass("F preview and owned key release survive default changes");

    ic.reset();ic.commits.clear();set("DefaultEnglish","False");set("DefaultFullSpace","False");
    text("su3");key(FcitxKey_Down);auto list=ic.inputPanel().candidateList();
    assert(list && list->size()>1);auto candidate=list->candidate(1).text().toString();
    original=view();apply();list=ic.inputPanel().candidateList();
    assert(view()==original && list && list->candidate(1).text().toString()==candidate && ic.commits.empty());
    pass("open native candidate selection survives identical Apply");
    std::cout<<"TOTAL "<<count<<" config preservation cases"<<std::endl;
}
