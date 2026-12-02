// SPDX-License-Identifier: MIT
// Headless end-to-end integration test for native Fcitx5 F-hold & composition.
#include "eim.h"

#include <chewing.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodentry.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>
#include <fcitx-utils/event.h>

#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <functional>
#include <iostream>
#include <string>
#include <vector>

using namespace fcitx;

namespace {

class TestInputContext final : public InputContext {
public:
    explicit TestInputContext(InputContextManager &manager)
        : InputContext(manager, "test-app") {
        created();
    }
    ~TestInputContext() override { destroy(); }

    const char *frontend() const override { return "test"; }

    std::vector<std::string> commits;

protected:
    void commitStringImpl(const std::string &text) override {
        commits.push_back(text);
    }
    void deleteSurroundingTextImpl(int, unsigned int) override {}
    void forwardKeyImpl(const ForwardKeyEvent &) override {}
    void updatePreeditImpl() override {}
};

bool sendKey(ChewingEngine &engine,
             const InputMethodEntry &entry,
             TestInputContext &ic,
             KeySym sym,
             KeyStates states = KeyStates(),
             bool isRelease = false,
             int timeMs = 0) {
    KeyEvent ev(&ic, Key(sym, states), isRelease, timeMs);
    if (states == KeyStates{KeyState::Shift}) {
        ev.setKey(Key(sym));
    }
    engine.keyEvent(entry, ev);
    return ev.filtered();
}

} // namespace

int main(int argc, char **argv) {
    assert(argc == 2);
    const std::filesystem::path home(argv[1]);
    std::filesystem::create_directories(home / "data");
    std::filesystem::create_directories(home / "config");
    setenv("HOME", home.c_str(), 1);
    setenv("XDG_DATA_HOME", (home / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (home / "config").c_str(), 1);
    char arg0[] = "test-140"; char arg1[] = "--disable=all";
    char *args[] = {arg0, arg1}; Instance instance(2, args);
    ChewingEngine engine(&instance);
    InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
    TestInputContext ic(instance.inputContextManager());
    auto preedit = [&] { return ic.inputPanel().preedit().toString(); };
    auto reading = [&] { return std::string(chewing_bopomofo_String_static(engine.context())); };
    auto key = [&](KeySym sym, int time, bool up = false, KeyStates mods = {}) {
        return sendKey(engine, entry, ic, sym, mods, up, time);
    };
    auto reset = [&] {
        InputContextEvent ev(&ic, EventType::InputContextReset); engine.reset(entry, ev);
        chewing_set_ChiEngMode(engine.context(), CHINESE_MODE);
        chewing_set_KBType(engine.context(), chewing_KBStr2Num("KB_DEFAULT"));
        ic.commits.clear(); ic.setCapabilityFlags({});
    };
    int count = 0;
    auto pass = [&](const char *name) { ++count; std::cout << "PASS " << name << '\n'; };
    for (auto pair : std::vector<std::pair<KeySym,std::string>>{{FcitxKey_2,"@"},{FcitxKey_r,"+"},{FcitxKey_j,"5"}}) {
        reset(); key(FcitxKey_f, 1000); assert(preedit() == "ㄑ");
        key(pair.first, 1040); assert(preedit() == pair.second); assert(reading().empty());
        key(FcitxKey_f, 1060, true); assert(ic.commits == std::vector<std::string>{pair.second});
        pass("early mapped chord");
    }
    for (auto pair : std::vector<std::pair<KeySym,std::string>>{{FcitxKey_u,"ㄑㄧ"},{FcitxKey_m,"ㄑㄩ"}}) {
        reset(); key(FcitxKey_f, 2000); key(pair.first, 2040);
        assert(reading() == pair.second); key(FcitxKey_f, 2100, true);
        assert(reading() == pair.second); assert(ic.commits.empty()); pass("U/M ordinary phonetics");
    }
    reset(); key(FcitxKey_f, 3000); key(FcitxKey_u, 3150); key(FcitxKey_f, 3160, true);
    assert(reading() == "ㄑㄧ"); pass("U exact deadline");
    reset(); chewing_set_ChiEngMode(engine.context(), SYMBOL_MODE);
    key(FcitxKey_f, 4000); key(FcitxKey_r, 4040); key(FcitxKey_f, 4050, true);
    std::string text; for (const auto &c : ic.commits) text += c;
    assert(text == "fr"); pass("English ordinary typing");
    reset(); chewing_set_KBType(engine.context(), chewing_KBStr2Num("KB_ET"));
    key(FcitxKey_f, 5000); key(FcitxKey_2, 5040); key(FcitxKey_f, 5050, true);
    assert(preedit() != "@"); assert(ic.commits.empty()); pass("alternate layout conservative");
    reset(); key(FcitxKey_F, 6000, false, KeyStates{KeyState::Shift});
    assert(preedit() == "F"); key(FcitxKey_F, 6050, true, KeyStates{KeyState::Shift}); pass("Shift F precedence");
    reset(); key(FcitxKey_f, 7000); key(FcitxKey_2, 7040); key(FcitxKey_BackSpace, 7050);
    assert(preedit().empty()); key(FcitxKey_f, 7060, true); assert(reading().empty());
    assert(ic.commits.empty()); pass("used empty layer never restores F");
    reset(); key(FcitxKey_f, 7500); key(FcitxKey_2, 7520); key(FcitxKey_Return, 7530);
    key(FcitxKey_u, 7540); assert(preedit() == "8"); key(FcitxKey_f, 7560, true);
    assert((ic.commits == std::vector<std::string>{"@", "8"})); pass("layer history survives Enter within deadline");
    reset(); key(FcitxKey_f, 8000); key(FcitxKey_f, 8020, true); assert(reading() == "ㄑ");
    key(FcitxKey_f, 8100); assert(preedit() == "ㄑ"); key(FcitxKey_f, 8120, true);
    assert(reading() == "ㄑ"); pass("borrowed reading short unused no duplicate");
    key(FcitxKey_f, 8200); key(FcitxKey_2, 8240); assert(preedit() == "@"); assert(reading().empty());
    key(FcitxKey_f, 8250, true); assert(ic.commits == std::vector<std::string>{"@"}); pass("borrowed reading early chord");
    key(FcitxKey_f, 8300); key(FcitxKey_r, 8340); assert(preedit() == "+");
    key(FcitxKey_f, 8350, true); pass("fresh gesture after borrowed reading removal");
    reset(); key(FcitxKey_f, 9000); key(FcitxKey_f, 9020, true);
    key(FcitxKey_f, 9100); key(FcitxKey_BackSpace, 9140); key(FcitxKey_f, 9160, true);
    assert(reading().empty()); assert(preedit().empty()); pass("ordinary backspace does not resurrect borrowed reading");
    reset(); key(FcitxKey_f, 10000); key(FcitxKey_u, 10030); key(FcitxKey_f, 10040, true);
    key(FcitxKey_f, 10100); key(FcitxKey_2, 10130);
    assert(reading() == "ㄑㄧ"); key(FcitxKey_f, 10150, true); pass("nonisolated syllable preserved");
    reset();
    for (KeySym sym : {FcitxKey_s, FcitxKey_u, FcitxKey_3}) key(sym, 11000);
    assert(chewing_buffer_Len(engine.context()) > 0);
    const std::string before = chewing_buffer_String_static(engine.context());
    const int cursor = chewing_cursor_Current(engine.context());
    key(FcitxKey_f, 11100); key(FcitxKey_f, 11120, true);
    key(FcitxKey_f, 11200); key(FcitxKey_2, 11240);
    assert(reading().empty()); assert(std::string(chewing_buffer_String_static(engine.context())) == before);
    assert(chewing_cursor_Current(engine.context()) == cursor);
    key(FcitxKey_f, 11260, true); pass("completed Chinese prefix and cursor preserved");
    reset(); key(FcitxKey_f, 12000);
    { InputContextEvent ev(&ic, EventType::InputContextFocusOut); engine.deactivate(entry, ev); }
    key(FcitxKey_f, 12030, true); assert(reading().empty()); assert(ic.commits.empty()); pass("focus cancel no replay");
    reset(); ic.setCapabilityFlags(CapabilityFlags{CapabilityFlag::Password});
    key(FcitxKey_f, 13000); key(FcitxKey_2, 13030); assert(preedit() != "@"); pass("sensitive input disables chord");
    reset(); key(FcitxKey_f, 14000); key(FcitxKey_2, 14030, false, KeyStates{KeyState::Repeat});
    assert(preedit() != "@"); key(FcitxKey_f, 14050, true); pass("repeated other key does not start early chord");
    reset(); key(FcitxKey_f, 15000); key(FcitxKey_2, 15030, false, KeyStates{KeyState::Ctrl});
    key(FcitxKey_f, 15050, true); assert(reading().empty()); pass("shortcut cancels preview without replay");
    reset(); key(FcitxKey_H, 15500, false, KeyStates{KeyState::Shift});
    key(FcitxKey_2, 15520); key(FcitxKey_o, 15540);
    assert(preedit() == "H2o"); key(FcitxKey_Tab, 15560);
    assert(preedit() == "H₂O"); pass("packaged catalog explicit chemical selection");
    reset(); key(FcitxKey_f, 16000); key(FcitxKey_f, 16020, true); key(FcitxKey_f, 16100);
    std::vector<std::unique_ptr<EventSourceTime>> timers;
    timers.push_back(instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC, now(CLOCK_MONOTONIC)+175000, 1000,
        [&](EventSourceTime *, uint64_t) {
            assert(preedit() == "ㄑ"); key(FcitxKey_f, 16300, true);
            assert(reading() == "ㄑ"); pass("borrowed reading timed unused no duplicate");
            key(FcitxKey_f, 16400); key(FcitxKey_2, 16430); key(FcitxKey_BackSpace, 16440);
            key(FcitxKey_f, 16450, true); assert(reading().empty()); assert(preedit().empty());
            pass("borrowed reading used and erased never restored");
            instance.eventLoop().exit(); return true;
        }));
    instance.eventLoop().exec();
    assert(!std::filesystem::exists(home / ".chewing"));
    assert(!std::filesystem::exists(home / "data/chewing"));
    std::cout << "PASS: " << count << " Linux 1.4 F regression cases\n";
}
