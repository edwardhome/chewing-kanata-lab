// SPDX-License-Identifier: MIT
// Load the real addon and verify editable letter alternatives in Shift-English composition.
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
    assert(argc == 3 || argc == 4);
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
    };
    auto key=[&](KeySym sym){send(sym);send(sym,true);};
    auto view=[&]{return ic.inputPanel().preedit().toString();};
    auto aux=[&]{return ic.inputPanel().auxDown().toString();};
    auto commits=[&]{std::string s;for(const auto &part:ic.commits)s+=part;return s;};
    auto set=[&](const std::string &name,const std::string &value){
        RawConfig c;c[name]=value;addon->setConfig(c);
    };
    const auto user=home/"config/ai-chewing/letter-variants.json";
    auto clear=[&](const std::string &table=std::string()){
        ic.setCapabilityFlags(CapabilityFlags{});ic.focusIn();
        instance.setCurrentInputMethod(&ic,"ai-chewing",false);ic.reset();ic.commits.clear();
        if(table.empty()) testfs::remove(user); else write(user,table);
        ChewingConfig defaults;RawConfig c;defaults.save(c);addon->setConfig(c);
        chewing_set_ChiEngMode(engine->context(),CHINESE_MODE);
        chewing_set_ShapeMode(engine->context(),HALFSHAPE_MODE);
    };
    auto letter=[&](char c='A',bool lower=false){
        const auto sym=static_cast<KeySym>(c);
        send(sym,false,KeyStates{KeyState::Shift});
        if(lower) clock+=260;
        send(sym,true,KeyStates{KeyState::Shift});send(FcitxKey_Shift_L,true);
        assert(view()==std::string(1,lower ? static_cast<char>(c-'A'+'a') : c));
    };
    // Deliberately independent fixture serializer: no product JSON parser is linked.
    auto table=[&](bool enabled=true,const std::string &aRow=std::string()){
        std::string value="{\"version\":1,\"enabled\":"+std::string(enabled?"true":"false")+",\"letters\":{";
        for(char c='a';c<='z';++c) {
            if(c!='a') value+=",";
            value+="\""+std::string(1,c)+"\":";
            if(c=='a' && !aRow.empty()) value+=aRow;
            else value+="[\""+std::string(1,c)+"\",\""+std::string(1,c-'a'+'A')+"\",\""+std::string(1,c)+"α\"]";
        }
        return value+"}}";
    };
    int count=0;auto pass=[&](const std::string &s){std::cout<<"PASS "<<++count<<" "<<s<<std::endl;};

    clear();letter();assert(commits().empty());key(FcitxKey_Return);
    assert(commits()=="A" && view().empty());pass("packaged default leaves original uppercase until explicit selection");
    clear();letter();key(FcitxKey_Tab);assert(view()=="a" && commits().empty());
    key(FcitxKey_Down);assert(view()=="Å");key(FcitxKey_Down);assert(view()=="α" && commits().empty());
    key(FcitxKey_Return);assert(commits()=="α" && view().empty());pass("packaged A alternatives preserve ordered a Å α and require explicit acceptance");
    clear();letter('L');key(FcitxKey_Tab);assert(view()=="l");key(FcitxKey_Tab);assert(view()=="Λ");
    key(FcitxKey_Tab);assert(view()=="λ");pass("packaged L alternatives expose uppercase and lowercase lambda");

    const auto custom=table();
    for(char c='A';c<='Z';++c) {
        for(bool lower:{false,true}) {
            clear(custom);letter(c,lower);
            const std::string raw(1,lower ? static_cast<char>(c-'A'+'a') : c);
            const std::string opposite(1,lower ? c : static_cast<char>(c-'A'+'a'));
            assert(aux().find("1/3")!=std::string::npos && aux().find("["+raw+"]")!=std::string::npos);
            key(FcitxKey_Tab);assert(view()==opposite && commits().empty());
            key(FcitxKey_Down);assert(view()==std::string(1,c-'A'+'a')+"α");
            key(FcitxKey_Up);assert(view()==opposite);key(FcitxKey_Up);assert(view()==raw);
            key(FcitxKey_Return);assert(commits()==raw);
            pass("real key pipeline maps "+raw+" to its own shared row and retains raw first");
        }
    }
    const auto aTable=table(true,"[\"a\",\"A\",\"Å\",\"α\"]");
    clear(aTable);letter();key(FcitxKey_Tab);key(FcitxKey_Tab);assert(view()=="Å");
    key(FcitxKey_b);assert(view()=="Ab" && commits().empty());
    key(FcitxKey_BackSpace);assert(view()=="A" && aux().find("1/4")!=std::string::npos);
    key(FcitxKey_Tab);key(FcitxKey_Tab);key(FcitxKey_Tab);assert(view()=="α");
    key(FcitxKey_Escape);assert(view().empty() && commits().empty() && aux().empty());
    pass("appending resets selected alternative to original; backspace rebuilds row; Escape cancels");
    clear(aTable);letter();key(FcitxKey_Tab);key(FcitxKey_Tab);assert(view()=="Å");key(FcitxKey_BackSpace);
    assert(view().empty() && commits().empty());pass("Backspace on selected multibyte alternative deletes the original letter");
    clear(aTable);letter();key(FcitxKey_Tab);ic.reset();
    assert(view().empty() && aux().empty() && commits().empty());letter('L');assert(view()=="L");
    pass("reset discards alternative selection before next composition");
    clear(aTable);letter();key(FcitxKey_Tab);ic.focusOut();other.focusIn();
    instance.setCurrentInputMethod(&other,"ai-chewing",false);
    assert(other.inputPanel().preedit().toString().empty() && other.commits.empty());
    other.focusOut();pass("focus change never transfers selected alternative to another context");

    std::string many="[";
    for(int i=0;i<64;++i){if(i)many+=",";many+="\"v"+std::to_string(i)+"\"";}
    many+="]";
    clear(table(true,many));letter();
    for(int i=0;i<64;++i) {
        key(FcitxKey_Tab);assert(view()=="v"+std::to_string(i));
        assert(aux().find("["+view()+"]")!=std::string::npos);
        assert(aux().find(std::to_string(i+2)+"/65")!=std::string::npos);
    }
    assert(aux().find("[A]")==std::string::npos);key(FcitxKey_Tab);
    assert(view()=="A" && aux().find("1/65")!=std::string::npos);
    key(FcitxKey_Up);assert(view()=="v63" && aux().find("[v63]")!=std::string::npos);
    key(FcitxKey_Return);assert(commits()=="v63");pass("all 64 alternatives are selectable and current five-item page follows selection");

    clear(table(false));letter();key(FcitxKey_Tab);assert(view()=="A" && aux().empty());
    pass("table enabled false suppresses alternatives without old one-letter completions");
    clear(aTable);set("EnableEngineeringLexicon","False");letter();key(FcitxKey_Tab);
    assert(view()=="A" && aux().empty());pass("global engineering toggle suppresses letter alternatives");
    clear(table(true,"[]"));letter();key(FcitxKey_Tab);assert(view()=="A" && aux().empty());
    pass("empty user row offers only original without merging packaged table");
    for(const auto &invalid:std::vector<std::string>{"invalid","{}","{\"version\":1,\"enabled\":true,\"enabled\":false,\"letters\":{}}",std::string(65537,' ')}) {
        clear(aTable);letter();key(FcitxKey_Tab);assert(view()=="a");
        clear(invalid);letter();key(FcitxKey_Tab);assert(view()=="A" && aux().empty());
        std::ifstream source(user);std::string unchanged((std::istreambuf_iterator<char>(source)),{});
        assert(unchanged==invalid);pass("invalid existing user file disables variants without stale table, fallback, or writes");
    }
    clear(aTable);letter('S');key(FcitxKey_i);key(FcitxKey_o);key(FcitxKey_2);
    assert(view()=="Sio2");key(FcitxKey_Tab);assert(view()=="SiO₂");
    key(FcitxKey_Return);assert(commits()=="SiO₂");pass("two-plus-letter engineering completion stays on existing lexicon path");
    clear(aTable);letter();key(FcitxKey_Tab);
    send(FcitxKey_F,false,KeyStates{KeyState::Shift});send(FcitxKey_F,true,KeyStates{KeyState::Shift});
    assert(view()=="AF" && commits().empty());pass("Shift F appends uppercase to original prefix instead of accepting letter preview");


    clear(aTable);letter();key(FcitxKey_space);assert(commits()=="A ");
    clear(aTable);letter();key(FcitxKey_Tab);key(FcitxKey_Tab);key(FcitxKey_Tab);
    key(FcitxKey_space);assert(commits()=="α ");
    pass("Space retains original normally and accepts an explicitly selected alternative");
    if(argc==4) {
        std::ifstream saved(argv[3],std::ios::binary);
        assert(saved.good());const std::string savedBytes((std::istreambuf_iterator<char>(saved)),{});
        clear(savedBytes);letter();
        for(const auto &expected:std::vector<std::string>{"Å","α","a","Æx"}) {
            key(FcitxKey_Tab);assert(view()==expected && commits().empty());
        }
        key(FcitxKey_Return);assert(commits()=="Æx");
        std::ifstream loaded(user,std::ios::binary);
        assert(std::string((std::istreambuf_iterator<char>(loaded)),{})==savedBytes);
        testfs::copy_file(user,home/"gui-saved-loaded.json");
        pass("exact GUI-saved bytes load A alternatives in saved order and accept multicharacter candidate");
        clear(savedBytes);letter('L');
        for(const auto &expected:std::vector<std::string>{"Λ","λ","l"}) {
            key(FcitxKey_Tab);assert(view()==expected && commits().empty());
        }
        key(FcitxKey_Return);assert(commits()=="l");
        pass("exact GUI-saved bytes load L alternatives without merging packaged defaults");
    }

    struct Step {std::function<void()> start;int waitMs;std::function<void()> check;};
    std::vector<Step> steps;
    steps.push_back({[&]{clear(aTable);send(FcitxKey_A,false,KeyStates{KeyState::Shift});},280,[&]{
        assert(view()=="a" && aux().find("[a]")!=std::string::npos);
        send(FcitxKey_a,true);send(FcitxKey_Shift_L,true);key(FcitxKey_Tab);assert(view()=="A");
        key(FcitxKey_Tab);assert(view()=="Å");pass("real initial-letter hold timer rebuilds shared table with lowercase raw first");
    }});
    steps.push_back({[&]{clear(aTable);letter();key(FcitxKey_Tab);key(FcitxKey_Tab);key(FcitxKey_Tab);
        assert(view()=="α");send(FcitxKey_f);assert(view()=="Af");},190,[&]{
        assert(view()=="A");key(FcitxKey_2);send(FcitxKey_f,true);
        assert(view()=="A@" && commits().empty());key(FcitxKey_Return);
        assert(commits()=="A@");pass("held F uses original uppercase prefix after Greek preview");
    }});
    steps.push_back({[&]{clear(aTable);letter('A',true);key(FcitxKey_Tab);key(FcitxKey_Tab);
        assert(view()=="Å");send(FcitxKey_f);},190,[&]{
        key(FcitxKey_2);send(FcitxKey_f,true);assert(view()=="a@" && commits().empty());
        pass("held F uses original lowercase prefix after letter preview");
    }});
    steps.push_back({[&]{clear(aTable);letter();key(FcitxKey_Tab);send(FcitxKey_f);},190,[&]{
        send(FcitxKey_f,true);assert(view()=="Af");pass("unused held F restores f once after original letter");
    }});
    steps.push_back({[&]{clear(aTable);letter();key(FcitxKey_Tab);send(FcitxKey_f);ic.reset();},190,[&]{
        send(FcitxKey_f,true);assert(view().empty() && commits().empty());
        pass("reset cancels pending F gesture without replaying original or alternative");
    }});
    size_t index=0;std::vector<std::unique_ptr<EventSourceTime>> timers;std::function<void()> run;
    run=[&]{if(index==steps.size()){std::cout<<"TOTAL "<<count<<" letter variant pipeline cases"<<std::endl;instance.eventLoop().exit();return;}
        steps[index].start();timers.push_back(instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+steps[index].waitMs*1000ULL,1000,
            [&](EventSourceTime*,uint64_t){clock+=steps[index].waitMs;steps[index].check();++index;run();return false;}));};
    run();instance.eventLoop().exec();
}
