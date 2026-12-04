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
#include <dlfcn.h>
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


    ic.focusIn(); instance.setCurrentInputMethod(&ic,"ai-chewing",false);
    uint32_t clock=1000;
    auto send=[&](KeySym sym,bool release=false,KeyStates mods=KeyStates{},uint32_t elapsed=30){
        KeyEvent e(&ic,Key(sym,mods),release,clock);ic.keyEvent(e);clock+=elapsed;
        return std::pair<bool,bool>{e.filtered(),e.accepted()};
    };
    auto key=[&](KeySym sym,KeyStates mods=KeyStates{}){send(sym,false,mods);send(sym,true,mods);};
    auto text=[&](const std::string&s){for(unsigned char c:s) key(static_cast<KeySym>(c));};
    auto mode=[&]{return chewing_get_ChiEngMode(engine->context());};
    auto set=[&](const std::string &name,const std::string &value){RawConfig cfg;cfg[name]=value;addon->setConfig(cfg);};
    auto clear=[&]{ic.reset();ic.commits.clear();ChewingConfig defaults;RawConfig cfg;defaults.save(cfg);addon->setConfig(cfg);chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);chewing_set_ShapeMode(engine->context(),HALFSHAPE_MODE);};
    auto tap=[&](uint32_t duration=25){send(FcitxKey_Shift_L,false,KeyStates{},duration);send(FcitxKey_Shift_L,true,KeyStates{KeyState::Shift});};
    int count=0;auto pass=[&](const std::string&s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};
    assert(*engine->config().PageSize==9 && !*engine->config().ChoiceBackward);
    assert(*engine->config().AutoShiftCursor && !*engine->config().SpaceAsSelection);
    assert(chewing_get_candPerPage(engine->context())==9);
    assert(chewing_get_phraseChoiceRearward(engine->context())==0);
    assert(chewing_get_autoShiftCur(engine->context())==1 && chewing_get_spaceAsSelection(engine->context())==0);
    pass("fresh settings match Windows page9 forward choice auto cursor and space behavior");
    RawConfig saved; saved["PageSize"]="10";saved["ChoiceBackward"]="True";
    saved["AutoShiftCursor"]="False";saved["SpaceAsSelection"]="True";addon->setConfig(saved);
    assert(*engine->config().PageSize==10 && *engine->config().ChoiceBackward);
    assert(!*engine->config().AutoShiftCursor && *engine->config().SpaceAsSelection);
    pass("explicit existing settings override new-install defaults");
    clear();set("DefaultEnglish","True");assert(mode()==SYMBOL_MODE);
    text("a");assert(ic.commits==std::vector<std::string>{"a"});
    assert(instance.inputMethod(&ic)=="ai-chewing");pass("DefaultEnglish uses internal English, retaining addon");
    ic.commits.clear();text("f");assert(ic.commits==std::vector<std::string>{"f"});pass("DefaultEnglish retains short F");
    clear();set("DefaultFullSpace","True");set("DefaultEnglish","True");
    assert(chewing_get_ShapeMode(engine->context())==FULLSHAPE_MODE);text("a");
    assert(ic.commits==std::vector<std::string>{"ａ"});pass("DefaultFullSpace produces fullwidth English");
    clear();set("EnableFullwidthToggleKey","True");key(FcitxKey_space,KeyStates{KeyState::Shift});
    assert(chewing_get_ShapeMode(engine->context())==FULLSHAPE_MODE);assert(mode()==CHINESE_MODE);
    key(FcitxKey_space,KeyStates{KeyState::Shift});assert(chewing_get_ShapeMode(engine->context())==HALFSHAPE_MODE);
    pass("Shift Space toggles shape without changing language");
    clear();key(FcitxKey_space,KeyStates{KeyState::Shift});
    assert(chewing_get_ShapeMode(engine->context())==HALFSHAPE_MODE);pass("disabled Shift Space leaves shape unchanged");
    clear();set("EscCleanAllBuf","True");text("hk4g4");key(FcitxKey_Escape);
    assert(ic.inputPanel().preedit().empty() && ic.commits.empty());pass("EscCleanAllBuf clears completed composition explicitly");
    clear();text("hk4g4");std::cout<<"BEFORE ESC "<<ic.inputPanel().preedit().toString()<<std::endl;key(FcitxKey_Escape);std::cout<<"AFTER ESC "<<ic.inputPanel().preedit().toString()<<" COMMITS "<<ic.commits.size()<<std::endl;
    assert(ic.inputPanel().preedit().toString()=="測試" && ic.commits.empty());
    pass("disabled EscCleanAllBuf preserves completed composition");
    ic.reset();assert(ic.inputPanel().preedit().empty());assert(chewing_get_escCleanAllBuf(engine->context())==0);
    pass("context reset clears stale text while preserving Escape preference");
    clear();set("EnableAutoLearn","False");assert(chewing_get_autoLearn(engine->context())==AUTOLEARN_DISABLED);
    set("EnableAutoLearn","True");assert(chewing_get_autoLearn(engine->context())==AUTOLEARN_ENABLED);
    pass("automatic learning setting is applied to native backend");
    clear();set("FullShapeSymbols","False");key(FcitxKey_exclam,KeyStates{KeyState::Shift});
    assert(ic.commits==std::vector<std::string>{"!"});assert(mode()==CHINESE_MODE);
    pass("disabled fullwidth Shift punctuation produces ASCII and restores Chinese mode");
    clear();key(FcitxKey_exclam,KeyStates{KeyState::Shift});key(FcitxKey_Return);
    assert(ic.commits==std::vector<std::string>{"！"});pass("enabled fullwidth Shift punctuation preserves native punctuation");
    clear();set("ShowNotification","False");tap();tap();assert(mode()==SYMBOL_MODE);
    assert(ic.inputPanel().auxUp().empty());pass("mode notification can be disabled");
    clear();tap();tap();assert(mode()==SYMBOL_MODE);assert(ic.inputPanel().auxUp().toString()=="EN");
    pass("enabled mode notification follows internal language");
    clear();set("ShiftKeySensitivity","100");tap(150);tap(150);assert(mode()==CHINESE_MODE);
    pass("Shift tap duration threshold rejects long presses independently of pair interval");
    clear();set("ShiftKeySensitivity","300");tap(150);tap(150);assert(mode()==SYMBOL_MODE);
    pass("configured longer Shift duration accepts two clean taps");
    clear();set("EnableCapsLock","True");
    key(FcitxKey_Caps_Lock);assert(mode()==SYMBOL_MODE); // release without lock models an unlit LED
    key(FcitxKey_Caps_Lock,KeyStates{KeyState::CapsLock});assert(mode()==CHINESE_MODE);
    pass("Caps Lock LED policy synchronizes from observed modifier state");
    send(FcitxKey_Caps_Lock,false);assert(mode()==CHINESE_MODE);
    send(FcitxKey_Caps_Lock,true,KeyStates{KeyState::CapsLock});assert(mode()==CHINESE_MODE);
    send(FcitxKey_Caps_Lock,false,KeyStates{KeyState::CapsLock});assert(mode()==SYMBOL_MODE);
    send(FcitxKey_Caps_Lock,true);assert(mode()==SYMBOL_MODE);
    pass("Caps Lock press and release switch once with real modifier transition");
    tap();tap();assert(mode()==SYMBOL_MODE);assert(instance.inputMethod(&ic)=="ai-chewing");
    pass("Caps mode disables double Shift and prevents native Shift from leaving addon");
    set("LockChineseOnCapsLock","False");send(FcitxKey_Caps_Lock,false);send(FcitxKey_Caps_Lock,true,KeyStates{KeyState::CapsLock});
    assert(mode()==SYMBOL_MODE);send(FcitxKey_Caps_Lock,false,KeyStates{KeyState::CapsLock});send(FcitxKey_Caps_Lock,true);
    assert(mode()==CHINESE_MODE);pass("Caps LED can instead lock English");
    clear();text("hk4g4");set("EnableCapsLock","True");
    auto before=ic.inputPanel().preedit().toString();send(FcitxKey_Caps_Lock,false,KeyStates{KeyState::CapsLock});send(FcitxKey_Caps_Lock,true);
    assert(ic.inputPanel().preedit().toString()==before && ic.commits.empty());pass("Caps change preserves unfinished Chinese text");
    clear();text("su3");key(FcitxKey_Down);
    auto list=ic.inputPanel().candidateList();assert(list && list->size()>1 && list->toCursorMovable());
    assert(list->cursorIndex()==0);key(FcitxKey_Right);assert(list->cursorIndex()==1);
    const auto chosen=list->candidate(1).text().toString();key(FcitxKey_Return);
    assert(ic.inputPanel().preedit().toString()==chosen);pass("arrow candidate cursor chooses highlighted Chinese candidate");
    clear();set("CursorCandidateList","False");text("su3");key(FcitxKey_Down);
    list=ic.inputPanel().candidateList();assert(list && !list->toCursorMovable() && list->cursorIndex()==-1);
    pass("candidate cursor can be disabled while native selection remains available");
    using GetInt=int(*)(const ChewingContext*,const char*);
    auto get=reinterpret_cast<GetInt>(dlsym(RTLD_DEFAULT,"chewing_config_get_int"));
    clear();set("SortCandidatesByFrequency","True");set("ConversionEngine","2");
    if(get){assert(get(engine->context(),"chewing.sort_candidates_by_frequency")==1);assert(get(engine->context(),"chewing.conversion_engine")==2);
        pass("modern backend applies candidate frequency sort and fuzzy conversion");
        for(int value:{0,1,2}){set("ConversionEngine",std::to_string(value));assert(get(engine->context(),"chewing.conversion_engine")==value);}
        pass("modern backend supports all three conversion modes");
    }else{assert(!*engine->config().SortCandidatesByFrequency && *engine->config().ConversionEngine==1);
        pass("legacy backend rejects unavailable modern options with explicit normalized defaults");}
    for(const auto &item:std::vector<std::pair<std::string,std::string>>{
        {"THL Pinyin Keyboard","KB_THL_PINYIN"},{"MPS2 Pinyin Keyboard","KB_MPS2_PINYIN"},
        {"Colemak Keyboard","KB_COLEMAK"},{"Colemak DH ANSI Keyboard","KB_COLEMAK_DH_ANSI"},
        {"Colemak DH Orth Keyboard","KB_COLEMAK_DH_ORTH"},{"Workman Keyboard","KB_WORKMAN"}}){
        clear();set("Layout",item.first);const int expected=chewing_KBStr2Num(item.second.c_str());
        if(expected>0){assert(chewing_get_KBType(engine->context())==expected);pass("supported extended layout: "+item.first);}
        else{assert(*engine->config().Layout==ChewingLayout::Default);assert(chewing_get_KBType(engine->context())==chewing_KBStr2Num("KB_DEFAULT"));
            pass("unsupported extended layout rejected: "+item.first);}
    }
    clear();set("DefaultEnglish","True");send(FcitxKey_f);
    std::unique_ptr<EventSourceTime> capsTimer;
    auto englishTimer=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+180000,0,
        [&](EventSourceTime*,uint64_t){
        clock+=200;key(FcitxKey_2);send(FcitxKey_f,true);
        assert(ic.commits==std::vector<std::string>{"@"});assert(instance.inputMethod(&ic)=="ai-chewing");
        pass("DefaultEnglish retains timed F symbol layer");
        clear();set("EnableCapsLock","True");set("LockChineseOnCapsLock","False");
        send(FcitxKey_Caps_Lock);send(FcitxKey_Caps_Lock,true,KeyStates{KeyState::CapsLock});
        assert(mode()==SYMBOL_MODE);send(FcitxKey_F,false,KeyStates{KeyState::CapsLock});
        capsTimer=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+180000,0,
            [&](EventSourceTime*,uint64_t){
            clock+=200;key(FcitxKey_2,KeyStates{KeyState::CapsLock});send(FcitxKey_F,true,KeyStates{KeyState::CapsLock});
            assert(ic.commits==std::vector<std::string>{"@"});assert(instance.inputMethod(&ic)=="ai-chewing");
            pass("Caps English retains timed F symbol layer");
            std::cout<<"TOTAL "<<count<<" typing settings cases"<<std::endl;
            instance.eventLoop().exit();return false;
        });return false;
    });instance.eventLoop().exec();
}
