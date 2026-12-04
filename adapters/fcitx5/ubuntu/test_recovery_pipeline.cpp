// SPDX-License-Identifier: MIT
// Real addon pipeline for explicit, deferred input recovery.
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
    auto key=[&](KeySym sym,KeyStates mods=KeyStates{}){send(sym,false,mods);send(sym,true,mods);};
    auto text=[&](const std::string&s){for(char c:s)key(static_cast<KeySym>(c));};
    int count=0;auto pass=[&](const std::string&s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    auto path=home/"config/ai-chewing/input-recovery.json";
    int serial=0;
    auto nowMs=[](){return std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();};
    std::string token;
    auto request=[&](int64_t offset=0){
        token=std::string(28,'0')+std::to_string(1000+(++serial));
        write(path,"{\"version\":1,\"request_id\":\""+token+"\",\"created_at_ms\":"+std::to_string(nowMs()+offset)+"}");
    };
    auto clear=[&]{
        ic.setCapabilityFlags(CapabilityFlags{});ic.focusIn();
        instance.setCurrentInputMethod(&ic,"ai-chewing",false);ic.reset();ic.commits.clear();
        set("EnableCapsLock","False");set("EnableAppInputRules","False");
        set("Layout","Default Keyboard");set("ShowNotification","False");
        chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
        chewing_set_ShapeMode(engine->context(),HALFSHAPE_MODE);
        testfs::remove(path);
    };
    clear();request();key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    pass("fresh explicit request restores internal Chinese on next safe key");
    chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    pass("successful request is consumed exactly once");
    request();key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    pass("a new request identity may restore again");
    clear();request(-31000);key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    write(path,"{\"version\":1,\"request_id\":\""+token+"\",\"created_at_ms\":"+std::to_string(nowMs())+"}");
    key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);pass("expired token stays consumed even if its timestamp is rewritten");
    clear();request(31000);key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    pass("future request is rejected");
    clear();request();ic.focusOut();key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    ic.focusIn();key(FcitxKey_F12);assert(mode()==CHINESE_MODE);pass("unfocused request waits for focused context");
    clear();request();ic.setCapabilityFlags(CapabilityFlag::Password);key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    ic.setCapabilityFlags(CapabilityFlags{});key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    pass("sensitive context defers without consuming request");
    clear();request();key(FcitxKey_F12,KeyStates{KeyState::Ctrl});assert(mode()==SYMBOL_MODE);
    key(FcitxKey_F12);assert(mode()==CHINESE_MODE);pass("held Ctrl defers until modifiers are released");
    clear();request();send(FcitxKey_Shift_L);assert(mode()==SYMBOL_MODE);
    send(FcitxKey_Shift_L,true,KeyStates{KeyState::Shift});assert(mode()==SYMBOL_MODE);
    key(FcitxKey_F12);assert(mode()==CHINESE_MODE);pass("modifier key itself cannot prematurely consume recovery");
    clear();request();send(FcitxKey_f);assert(mode()==SYMBOL_MODE);
    key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);send(FcitxKey_f,true);
    key(FcitxKey_F12);assert(mode()==CHINESE_MODE);pass("held F and owned release defer recovery");
    clear();chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);text("hk4g4");auto original=view();
    assert(original=="測試");request();key(FcitxKey_Left);assert(view()==original && ic.commits.empty());
    ic.reset();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    pass("Chinese composition is preserved and request remains pending");
    clear();chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);text("h");original=view();request();
    key(FcitxKey_Left);assert(view()==original && ic.commits.empty());
    ic.reset();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    pass("incomplete Bopomofo reading is never discarded");
    clear();chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    key(FcitxKey_S,KeyStates{KeyState::Shift});assert(view()=="S");request();
    key(FcitxKey_Left);assert(view()=="S" && ic.commits.empty());ic.reset();
    chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    pass("ASCII marked text is preserved and request stays pending");
    clear();set("EnableCapsLock","True");set("LockChineseOnCapsLock","True");request();
    key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    key(FcitxKey_F12,KeyStates{KeyState::CapsLock});assert(mode()==CHINESE_MODE);
    pass("Caps-locked English defers until the observed LED selects Chinese");
    clear();set("Layout","ETen Keyboard");chewing_set_ShapeMode(engine->context(),FULLSHAPE_MODE);
    auto *same=engine->context();chewing_userphrase_add(same,"測試","ㄘㄜˋ ㄕˋ");
    assert(chewing_userphrase_lookup(same,"測試","ㄘㄜˋ ㄕˋ")==1);
    request();key(FcitxKey_F12);
    assert(engine->context()==same && mode()==CHINESE_MODE &&
        chewing_get_ShapeMode(same)==FULLSHAPE_MODE && chewing_get_KBType(same)==chewing_KBStr2Num("KB_ET"));
    assert(chewing_userphrase_lookup(same,"測試","ㄘㄜˋ ㄕˋ")==1);
    pass("recovery retains layout, shape, same dictionary handle and synthetic learned phrase");
    clear();set("EnableAppInputRules","True");
    write(home/"config/ai-chewing/app-rules.json","{\"version\":1,\"rules\":[{\"app_id\":\"test-one\",\"display_name\":\"Terminal\",\"mode\":\"english\"}]}");
    RawConfig all;engine->config().save(all);addon->setConfig(all);
    TestIC other(instance.inputContextManager(),"other-app");
    auto visit=[&]{ic.focusOut();other.focusIn();instance.setCurrentInputMethod(&other,"ai-chewing",false);
        other.focusOut();ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);};
    visit();assert(mode()==SYMBOL_MODE);request();key(FcitxKey_F12);assert(mode()==CHINESE_MODE);
    ic.focusOut();ic.focusIn();assert(mode()==CHINESE_MODE);
    pass("terminal APP English default cannot undo recovery within the same visit");
    visit();assert(mode()==SYMBOL_MODE);pass("a genuinely new terminal visit still uses its configured default");
    clear();write(path,"{\"version\":1,\"request_id\":\"invalid\",\"created_at_ms\":1}");key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    write(path,std::string(1025,'x'));key(FcitxKey_F12);assert(mode()==SYMBOL_MODE);
    pass("malformed and oversized requests fail closed");
    clear();auto external=home/"synthetic-request.json";write(external,"unchanged");testfs::create_symlink(external,path);
    key(FcitxKey_F12);assert(mode()==SYMBOL_MODE && testfs::is_symlink(path));
    pass("linked request files are preserved and ignored");
    std::cout<<"TOTAL "<<count<<" recovery cases"<<std::endl;
}
