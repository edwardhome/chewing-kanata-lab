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

    ic.focusIn();
    instance.setCurrentInputMethod(&ic,"ai-chewing",false);
    uint32_t clock=1000;
    auto key=[&](KeySym sym) {
        KeyEvent down(&ic,Key(sym),false,clock); ic.keyEvent(down);
        KeyEvent up(&ic,Key(sym),true,clock+10); ic.keyEvent(up); clock+=30;
    };
    auto text=[&](const std::string &value){for (unsigned char ch:value) key(static_cast<KeySym>(ch));};
    auto clear=[&]{ic.reset();ic.commits.clear();chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);};
    int count=0;
    auto pass=[&](const std::string &s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    auto kb=[&]{return chewing_get_KBType(engine->context());};
    auto bpmf=[&]{return std::string(chewing_bopomofo_String_static(engine->context()));};
    assert(kb()==chewing_KBStr2Num("KB_DEFAULT"));
    pass("fresh configuration defaults to standard Bopomofo");
    const std::vector<std::pair<std::string,std::string>> layouts={
        {"Default Keyboard","KB_DEFAULT"},{"Hsu's Keyboard","KB_HSU"},
        {"IBM Keyboard","KB_IBM"},{"Gin-Yieh Keyboard","KB_GIN_YIEH"},
        {"ETen Keyboard","KB_ET"},{"ETen26 Keyboard","KB_ET26"},
        {"Dvorak Keyboard","KB_DVORAK"},{"Dvorak Keyboard with Hsu's support","KB_DVORAK_HSU"},
        {"DACHEN_CP26 Keyboard","KB_DACHEN_CP26"},{"Han-Yu PinYin Keyboard","KB_HANYU_PINYIN"},
        {"Carpalx Keyboard","KB_CARPALX"}};
    for(const auto &layout:layouts){
        clear();RawConfig cfg;cfg["Layout"]=layout.first;addon->setConfig(cfg);
        const int expected = chewing_KBStr2Num(layout.second.c_str());
        assert(layout.second == "KB_DEFAULT" || expected > 0);
        assert(kb()==expected);
        pass("layout enum maps correctly: "+layout.first);
    }
    auto layout=[&](const std::string &name){clear();RawConfig cfg;cfg["Layout"]=name;addon->setConfig(cfg);};
    layout("Default Keyboard");
    for(const auto &item:std::vector<std::pair<std::string,std::string>>{{"h","ㄘ"},{"k","ㄜ"},{"g","ㄕ"}}){
        clear();text(item.first);assert(bpmf()==item.second);pass("standard key "+item.first+" produces "+item.second);
    }
    clear();text("hk4g4");
    std::cout<<"STANDARD PREEDIT "<<ic.inputPanel().preedit().toString()<<std::endl;
    assert(ic.inputPanel().preedit().toString()=="測試");
    key(FcitxKey_Return);assert(ic.commits==std::vector<std::string>{"測試"});
    pass("standard hk4g4 Enter commits 測試 through real addon event pipeline");
    layout("ETen Keyboard");text("h");
    std::cout<<"ETEN h "<<bpmf()<<std::endl;
    assert(bpmf()!="ㄘ");pass("ETen is a different keyboard, not shifted standard mapping");
    clear();text("hk4g4");
    assert(ic.inputPanel().preedit().toString()!="測試");
    std::cout<<"ETEN STANDARD-SEQUENCE PREEDIT "<<ic.inputPanel().preedit().toString()<<std::endl;
    pass("standard 測試 sequence is incompatible with explicit ETen selection");
    layout("Default Keyboard");text("hk4g4");key(FcitxKey_Return);
    assert(ic.commits==std::vector<std::string>{"測試"});
    pass("switching back to standard restores 測試 without reinstalling addon");
    std::cout<<"TOTAL "<<count<<" layout cases"<<std::endl;
}
