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
    TestIC ic(instance.inputContextManager(),"org.gnome.Ptyxis");
    TestIC other(instance.inputContextManager(),"org.gnome.Nautilus");
    TestIC editor(instance.inputContextManager(),"test-editor");
    TestIC executable(instance.inputContextManager(),"ptyxis");
    TestIC ghosttyDesktop(instance.inputContextManager(),"com.mitchellh.ghostty");
    TestIC ghosttyExecutable(instance.inputContextManager(),"ghostty");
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

    int count=0;
    auto pass=[&](const char *s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    auto focus=[&](TestIC &target){
        ic.focusOut(); other.focusOut(); editor.focusOut();
        executable.focusOut(); ghosttyDesktop.focusOut(); ghosttyExecutable.focusOut();
        target.focusIn(); instance.setCurrentInputMethod(&target,"ai-chewing",false);
    };
    focus(ghosttyDesktop);assert(mode()==SYMBOL_MODE);pass("bundled Ghostty desktop ID enters internal English");
    focus(editor);chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    focus(ghosttyExecutable);assert(mode()==SYMBOL_MODE);pass("bundled Ghostty executable ID enters internal English");
    focus(ic);active();assert(mode()==SYMBOL_MODE);pass("bundled Ptyxis default enters internal English");
    tap(1000);tap(1100);assert(mode()==CHINESE_MODE);
    focus(ic);assert(mode()==CHINESE_MODE);pass("double Shift manual override survives same-app refocus");
    focus(other);assert(mode()==SYMBOL_MODE);pass("bundled Nautilus default enters internal English");
    focus(ic);assert(mode()==SYMBOL_MODE);pass("new app visit reapplies default");
    tap(2000);tap(2100);assert(mode()==CHINESE_MODE);
    focus(editor);instance.setCurrentInputMethod(&editor,"keyboard-us",false);
    focus(ic);assert(mode()==SYMBOL_MODE);pass("visiting another app in keyboard mode ends previous visit");
    write(home/"config/ai-chewing/app-rules.json",R"({"version":1,"rules":[{"app_id":"org.gnome.Ptyxis","display_name":"Terminal","mode":"bopomofo"}]})");
    focus(ic);assert(mode()==SYMBOL_MODE);pass("editing rules does not override current visit");
    focus(editor);focus(ic);assert(mode()==CHINESE_MODE);pass("user file overrides bundled defaults next visit without restart");
    write(home/"config/ai-chewing/app-rules.json",R"({"version":1,"rules":[]})");
    focus(editor);focus(ic);assert(mode()==CHINESE_MODE);pass("explicit empty user rules disable bundled defaults");
    write(home/"config/ai-chewing/app-rules.json","invalid json");
    focus(editor);focus(ic);assert(mode()==CHINESE_MODE);pass("malformed user rules fail closed without overwrite");
    write(home/"config/ai-chewing/app-rules.json",R"({"version":1,"rules":[{"app_id":"ptyxis","display_name":"Terminal","mode":"bopomofo"},{"app_id":"org.gnome.ptyxis","display_name":"Terminal","mode":"bopomofo"}]})");
    focus(editor);chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
    focus(executable);assert(mode()==CHINESE_MODE);pass("group edit applies through executable ID");
    focus(editor);chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
    focus(ic);assert(mode()==CHINESE_MODE);pass("same group edit applies through desktop ID");
    write(home/"config/ai-chewing/app-rules.json",R"({"version":1,"rules":[]})");
    focus(editor);chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    focus(executable);assert(mode()==CHINESE_MODE);pass("group removal does not leave an English alias active");
    testfs::remove(home/"config/ai-chewing/app-rules.json");
    focus(editor);ic.setCapabilityFlags(CapabilityFlag::Password);
    chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    focus(ic);assert(mode()==CHINESE_MODE);pass("password context does not apply app rules");
    ic.setCapabilityFlags(CapabilityFlags{});
    chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    chewing_handle_Default(engine->context(),'f');
    auto before=std::string(chewing_bopomofo_String_static(engine->context()));assert(!before.empty());
    InputContextEvent activation(&ic,EventType::InputContextFocusIn);
    static_cast<InputMethodEngine *>(engine)->activate(*instance.inputMethodEntry(&ic),activation);
    assert(mode()==CHINESE_MODE && std::string(chewing_bopomofo_String_static(engine->context()))==before);
    pass("activation with pending phonetic composition preserves text and mode");
    ic.reset();focus(editor);focus(ic);assert(mode()==SYMBOL_MODE);
    RawConfig cfg;cfg["EnableAppInputRules"]="False";addon->setConfig(cfg);
    chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    focus(editor);focus(ic);assert(mode()==CHINESE_MODE);pass("feature toggle disables defaults");
    cfg["EnableAppInputRules"]="True";addon->setConfig(cfg);
    focus(editor);focus(ic);assert(mode()==SYMBOL_MODE);ic.commits.clear();
    cfg["EnableCapsLock"]="True";addon->setConfig(cfg);
    chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
    focus(editor);focus(ic);assert(mode()==CHINESE_MODE);
    pass("Caps mode policy has priority over app English defaults");
    cfg["EnableCapsLock"]="False";addon->setConfig(cfg);
    focus(editor);focus(ic);assert(mode()==SYMBOL_MODE);
    key(FcitxKey_f,3000);key(FcitxKey_f,3025,true);
    assert(ic.commits==std::vector<std::string>{"f"});ic.commits.clear();pass("app English short F remains lowercase");
    key(FcitxKey_f,4000);
    auto stop=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+180000,0,
        [&](EventSourceTime*,uint64_t){
        key(FcitxKey_2,4200);key(FcitxKey_f,4225,true);
        assert(ic.commits==std::vector<std::string>{"@"});active();
        pass("app English keeps F symbol layer");
        std::cout<<"TOTAL "<<count<<" app rules pipeline cases"<<std::endl;
        instance.eventLoop().exit();return false;});
    instance.eventLoop().exec();
}
