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
#include <fcitx/action.h>
#include <fcitx/userinterfacemanager.h>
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
    const char *frontend() const override { return frontendId.c_str(); }
    std::string frontendId="dbus";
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
    char a0[]="test-double-shift", a1[]="--disable=all", a2[]="--enable=ai-chewing,keyboard,chttrans";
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
    TestIC editor(instance.inputContextManager(),"test-editor");
    auto send=[&](TestIC &target,KeySym sym,uint32_t time,bool release=false,KeyStates mods=KeyStates(),int code=0) {
        KeyEvent e(&target,Key(sym,mods,code),release,time);
        target.keyEvent(e); // InputContext -> Instance::postEvent -> registered phases.
        return std::pair<bool,bool>{e.filtered(),e.accepted()};
    };
    auto key=[&](KeySym sym,uint32_t time,bool release=false,KeyStates mods=KeyStates(),int code=0){
        return send(ic,sym,time,release,mods,code);
    };
    auto tap=[&](uint32_t t,KeySym sym=FcitxKey_Shift_L){
        auto down=key(sym,t); auto up=key(sym,t?t+25:0,true,KeyStates{KeyState::Shift});
        assert(down.first && !down.second && up.first && !up.second);
    };
    auto mode=[&]{return chewing_get_ChiEngMode(engine->context());};
    auto active=[&]{assert(instance.inputMethodEngine(&ic)==engine);assert(instance.inputMethod(&ic)=="ai-chewing");};


    int count=0;
    auto pass=[&](const char *s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    ic.focusIn();instance.setCurrentInputMethod(&ic,"ai-chewing",false);active();
    auto clear=[&]{ic.reset();ic.commits.clear();ic.setCapabilityFlags(CapabilityFlags{});ic.frontendId="dbus";chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);};
    auto bind=[&](const std::string &action,const std::string &param=""){
        write(home/"config/ai-chewing/keybindings.json","{\"version\":1,\"bindings\":[{\"key\":\"Ctrl+F10\",\"action\":\""+action+"\",\"param\":\""+param+"\"}]}");
    };
    bind("text","hello");key(FcitxKey_F10,1000,false,KeyState::Ctrl);
    assert(ic.commits==std::vector<std::string>{"hello"});pass("custom text dispatches exact string");
    clear();for(char c:std::string("su3cl3"))key(static_cast<KeySym>(c),1100);
    const auto original=std::string(chewing_buffer_String_static(engine->context()));assert(!original.empty());
    key(FcitxKey_F10,1200,false,KeyState::Ctrl);
    assert(ic.commits==std::vector<std::string>({original,"hello"}));pass("text shortcut commits completed original before appended text");
    clear();key(FcitxKey_s,1300);auto reading=std::string(chewing_bopomofo_String_static(engine->context()));
    key(FcitxKey_F10,1400,false,KeyState::Ctrl);assert(ic.commits.empty()&&reading==chewing_bopomofo_String_static(engine->context()));
    pass("unfinished phonetic reading blocks text shortcut without discarding original");
    clear();ic.setCapabilityFlags(CapabilityFlag::Password);key(FcitxKey_F10,1500,false,KeyState::Ctrl);
    assert(ic.commits.empty());pass("sensitive context bypasses shortcuts");
    clear();key(FcitxKey_F10,1600,false,KeyStates{KeyState::Ctrl,KeyState::Shift});assert(ic.commits.empty());
    pass("modifier matching is exact");
    key(FcitxKey_F10,1700,true,KeyState::Ctrl);assert(ic.commits.empty());pass("key release does not duplicate shortcut");
    bind("toggle_hsu_keyboard");key(FcitxKey_F10,1800,false,KeyState::Ctrl);
    assert(chewing_get_KBType(engine->context())==chewing_KBStr2Num("KB_HSU"));
    key(FcitxKey_F10,1900,false,KeyState::Ctrl);assert(chewing_get_KBType(engine->context())==chewing_KBStr2Num("KB_DEFAULT"));
    pass("custom keyboard shortcut toggles Hsu and standard");
    testfs::remove(home/"config/ai-chewing/keybindings.json");
    auto *conversion=instance.userInterfaceManager().lookupAction("chttrans");assert(conversion);
    const auto label=conversion->shortText(&ic);
    key(FcitxKey_F12,2000,false,KeyState::Ctrl);assert(conversion->shortText(&ic)!=label);
    key(FcitxKey_F12,2100,false,KeyState::Ctrl);assert(conversion->shortText(&ic)==label);
    pass("default Ctrl F12 invokes real chttrans addon twice");
    // Physical maps: intentionally misleading keysym proves raw code is used.
    const std::string expected=",gwwwd";
    for(int layout=1;layout<=6;++layout){
        clear();RawConfig cfg;cfg["SimulateEnglishLayout"]=std::to_string(layout);addon->setConfig(cfg);
        chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
        key(FcitxKey_z,2200+layout,false,KeyStates{},25);
        assert(ic.commits==std::vector<std::string>{std::string(1,expected[layout-1])});
    }
    pass("all six physical layouts ignore misleading keysym");
    clear();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);key(FcitxKey_w,2300);
    assert(ic.commits==std::vector<std::string>{"w"});pass("zero keycode safely keeps original keysym");
    clear();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);ic.frontendId="unknown";key(FcitxKey_w,2400,false,KeyStates{},25);
    assert(ic.commits==std::vector<std::string>{"w"});pass("unknown frontend does not assume XKB physical code");
    clear();RawConfig cfg;cfg["SimulateEnglishLayout"]="1";addon->setConfig(cfg);chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
    key(FcitxKey_f,2500,false,KeyStates{},41);key(FcitxKey_f,2525,true,KeyStates{},41);
    assert(ic.commits==std::vector<std::string>{"u"});pass("physical F tap restores mapped English character exactly once");
    clear();chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
    key(FcitxKey_F,2600,false,KeyState::Shift,41);assert(ic.commits==std::vector<std::string>{"F"});
    pass("Shift F retains explicit uppercase F priority");
    clear();key(FcitxKey_w,2700,false,KeyStates{},25);
    assert(std::string(chewing_bopomofo_String_static(engine->context()))=="ㄊ");pass("English simulation does not remap Chinese phonetics");
    // Exact-forget rearward fixture; forward direction is exercised separately below.
    clear();cfg["SimulateEnglishLayout"]="0";cfg["ChoiceBackward"]="True";addon->setConfig(cfg);
    chewing_set_autoLearn(engine->context(),0);
    assert(chewing_userphrase_add(engine->context(),"妳好","ㄋㄧˇ ㄏㄠˇ")>=0);
    assert(chewing_userphrase_add(engine->context(),"妳好","ㄋㄧˊ ㄏㄠˇ")>=0);
    assert(chewing_userphrase_lookup(engine->context(),"妳好","ㄋㄧˇ ㄏㄠˇ")==1);
    for(char c:std::string("su3cl3"))key(static_cast<KeySym>(c),2800);
    key(FcitxKey_Down,2900);
    auto findPhrase=[&](const std::string &phrase){
        for(int page=0;page<30;++page){
            auto list=ic.inputPanel().candidateList();if(!list)return false;
            for(int i=0;i<list->size();++i){
                if(list->candidate(list->cursorIndex()).text().toString()==phrase)return true;
                list->toCursorMovable()->nextCandidate();
            }
            if(!list->toPageable()||!list->toPageable()->hasNext())return false;
            list->toPageable()->next();
        }return false;
    };
    assert(findPhrase("妳好"));
    const auto before=std::string(chewing_buffer_String_static(engine->context()));
    auto originalPhones=chewing_get_phoneSeq(engine->context());
    std::vector<unsigned short> phonesBefore(originalPhones,originalPhones+chewing_get_phoneSeqLen(engine->context()));chewing_free(originalPhones);
    key(FcitxKey_Delete,3000,false,KeyState::Ctrl);
    assert(chewing_userphrase_lookup(engine->context(),"妳好","ㄋㄧˇ ㄏㄠˇ")==0);
    assert(chewing_userphrase_lookup(engine->context(),"妳好","ㄋㄧˊ ㄏㄠˇ")==1);
    auto afterPhones=chewing_get_phoneSeq(engine->context());
    assert(chewing_get_phoneSeqLen(engine->context())==static_cast<int>(phonesBefore.size()));
    assert(std::equal(phonesBefore.begin(),phonesBefore.end(),afterPhones));chewing_free(afterPhones);
    assert(chewing_buffer_Len(engine->context())==2&&ic.commits.empty());
    pass("Ctrl Delete forgets exact phrase-reading pair; preserves homograph, phonetics and composition length");
    clear();key(FcitxKey_Delete,3100,false,KeyState::Ctrl);
    assert(chewing_userphrase_lookup(engine->context(),"妳好","ㄋㄧˊ ㄏㄠˇ")==1);
    pass("Ctrl Delete without candidate cannot remove user data");

    clear();chewing_set_autoLearn(engine->context(),0);
    chewing_userphrase_add(engine->context(),"祢好","ㄋㄧˇ ㄏㄠˇ");
    assert(chewing_userphrase_lookup(engine->context(),"祢好","ㄋㄧˇ ㄏㄠˇ")==1);
    for(char c:std::string("su3cl3su3cl3"))key(static_cast<KeySym>(c),3200);
    key(FcitxKey_Down,3300);assert(findPhrase("祢好"));
    assert(chewing_cursor_Current(engine->context())==2 || chewing_cursor_Current(engine->context())==3);
    key(FcitxKey_Delete,3400,false,KeyState::Ctrl);
    assert(chewing_userphrase_lookup(engine->context(),"祢好","ㄋㄧˇ ㄏㄠˇ")==0);
    assert(chewing_userphrase_lookup(engine->context(),"妳好","ㄋㄧˊ ㄏㄠˇ")==1);
    pass("forget maps candidate span at nonzero native cursor");
    clear();cfg["ChoiceBackward"]="False";addon->setConfig(cfg);chewing_set_autoLearn(engine->context(),0);
    chewing_userphrase_add(engine->context(),"擬好","ㄋㄧˇ ㄏㄠˇ");
    assert(chewing_userphrase_lookup(engine->context(),"擬好","ㄋㄧˇ ㄏㄠˇ")==1);
    for(char c:std::string("su3cl3su3cl3"))key(static_cast<KeySym>(c),3450);
    key(FcitxKey_Home,3460);key(FcitxKey_Down,3470);assert(findPhrase("擬好"));
    key(FcitxKey_Delete,3480,false,KeyState::Ctrl);
    assert(chewing_userphrase_lookup(engine->context(),"擬好","ㄋㄧˇ ㄏㄠˇ")==0);
    assert(chewing_userphrase_lookup(engine->context(),"妳好","ㄋㄧˊ ㄏㄠˇ")==1);
    pass("forward choice removes exact selected reading without rearward adjustment");
    clear();cfg["ChoiceBackward"]="True";addon->setConfig(cfg);chewing_set_autoLearn(engine->context(),0);
    chewing_userphrase_add(engine->context(),"妮好","ㄋㄧˇ ㄏㄠˇ");
    assert(chewing_userphrase_lookup(engine->context(),"妮好","ㄋㄧˇ ㄏㄠˇ")==1);
    key(FcitxKey_exclam,3500,false,KeyState::Shift);
    for(char c:std::string("su3cl3"))key(static_cast<KeySym>(c),3600);
    key(FcitxKey_Down,3700);assert(findPhrase("妮好"));
    assert(chewing_buffer_Len(engine->context())!=chewing_get_phoneSeqLen(engine->context()));
    key(FcitxKey_Delete,3800,false,KeyState::Ctrl);
    assert(chewing_userphrase_lookup(engine->context(),"妮好","ㄋㄧˇ ㄏㄠˇ")==1);
    assert(ic.inputPanel().auxUp().toString().find("原詞庫保留")!=std::string::npos);
    pass("mixed symbol buffer safely rejects ambiguous phone index with visible error");
    assert(ic.inputPanel().candidateList());ic.reset();
    assert(chewing_buffer_Len(engine->context())==0 && std::string(chewing_bopomofo_String_static(engine->context())).empty());
    assert(!ic.inputPanel().candidateList());
    pass("framework reset discards open native candidates and all old composition");
    clear();cfg["SimulateEnglishLayout"]="1";addon->setConfig(cfg);chewing_set_ChiEngMode(engine->context(),SYMBOL_MODE);
    key(FcitxKey_f,4000,false,KeyStates{},41);
    auto stop=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+180000,0,
        [&](EventSourceTime*,uint64_t){
        key(FcitxKey_2,4200,false,KeyStates{},11);key(FcitxKey_f,4225,true,KeyStates{},41);
        assert(ic.commits==std::vector<std::string>{"@"});active();
        pass("simulated English retains F layer and does not replay mapped tap after use");
        std::cout<<"TOTAL "<<count<<" shortcut/layout pipeline cases"<<std::endl;
        instance.eventLoop().exit();return false;});
    instance.eventLoop().exec();
}
