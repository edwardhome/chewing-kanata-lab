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
    if (argc != 2) {
        std::cerr << "Usage: " << argv[0] << " <temp-home>\n";
        return 2;
    }
    std::filesystem::path tempHome(argv[1]);
    std::filesystem::create_directories(tempHome / "data");
    std::filesystem::create_directories(tempHome / "config");
    setenv("HOME", tempHome.c_str(), 1);
    setenv("XDG_DATA_HOME", (tempHome / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (tempHome / "config").c_str(), 1);

    char arg0[] = "test-f-hold-e2e";
    char arg1[] = "--disable=all";
    char *fargv[] = {arg0, arg1};
    Instance instance(2, fargv);

    ChewingEngine engine(&instance);
    InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
    TestInputContext ic(instance.inputContextManager());
    ic.setCapabilityFlags(CapabilityFlags{});
    auto preeditStr = [&ic]() { return ic.inputPanel().preedit().toString(); };
    auto resetEngine = [&]() {
        InputContextEvent resetEv(&ic, EventType::InputContextReset);
        engine.reset(entry, resetEv);
    };

    // --- Synchronous pre-deadline & guard cases ---

    // 1. Keydown F -> immediate native preview "ㄑ", ChewingContext untouched
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 1000);
    assert(preeditStr() == "ㄑ");
    assert(std::string(chewing_bopomofo_String_static(engine.context())).empty());

    // 2. Release F quickly -> preview retracted, 'f' replayed into ChewingContext
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), true, 1050);
    assert(std::string(chewing_bopomofo_String_static(engine.context())) == "ㄑ");
    resetEngine();
    assert(preeditStr().empty());

    // 3. Keydown F + Keydown U ('ㄧ') before deadline -> "ㄑㄧ", then F release consumed
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 2000);
    assert(preeditStr() == "ㄑ");
    sendKey(engine, entry, ic, FcitxKey_u, KeyStates(), false, 2080);
    assert(std::string(chewing_bopomofo_String_static(engine.context())) == "ㄑㄧ");
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), true, 2120);
    assert(std::string(chewing_bopomofo_String_static(engine.context())) == "ㄑㄧ");
    resetEngine();

    // 4. Shift+F does not trigger F-hold preview (starts English ShiftLetter composition 'F')
    sendKey(engine, entry, ic, FcitxKey_F, KeyStates{KeyState::Shift}, false, 6000);
    assert(preeditStr() == "F");
    assert(chewing_bopomofo_String_static(engine.context())[0] == '\0');
    ic.commits.clear();
    sendKey(engine, entry, ic, FcitxKey_F, KeyStates{KeyState::Shift}, true, 6040);
    resetEngine();

    // 5. Password field disables F-hold (goes directly to ChewingContext, no F-hold)
    ic.setCapabilityFlags(CapabilityFlags{CapabilityFlag::Password});
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 8000);
    assert(std::string(chewing_bopomofo_String_static(engine.context())) == "ㄑ");
    ic.setCapabilityFlags(CapabilityFlags{});
    resetEngine();

    // 6. FocusOut cancels preview without cross-field replay
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 9000);
    assert(preeditStr() == "ㄑ");
    {
        InputContextEvent focusOut(&ic, EventType::InputContextFocusOut);
        engine.deactivate(entry, focusOut);
    }
    assert(std::string(chewing_bopomofo_String_static(engine.context())).empty());
    assert(ic.commits.empty());

    // --- Asynchronous real EventLoop timer cases ---
    std::vector<std::unique_ptr<EventSourceTime>> timers;
    auto scheduleAfter = [&](uint64_t ms, std::function<void()> fn) {
        timers.push_back(instance.eventLoop().addTimeEvent(
            CLOCK_MONOTONIC, now(CLOCK_MONOTONIC) + ms * 1000ULL, 1000ULL,
            [fn = std::move(fn)](EventSourceTime *, uint64_t) {
                fn();
                return true;
            }));
    };

    // 7. Keydown F -> wait 175ms -> Held (preview retracted) -> unused release restores 'f' once
    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 3000);
    assert(preeditStr() == "ㄑ");

    scheduleAfter(175, [&]() {
        assert(preeditStr().empty()); // preview retracted on BeginLayer
        sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), true, 3180);
        assert(std::string(chewing_bopomofo_String_static(engine.context())) == "ㄑ");
        resetEngine();

        // 8. Used Held + BackSpace to empty -> does NOT restore 'f'
        sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 4000);
        scheduleAfter(175, [&]() {
            sendKey(engine, entry, ic, FcitxKey_r, KeyStates(), false, 4200);
            assert(preeditStr() == "+");
            sendKey(engine, entry, ic, FcitxKey_BackSpace, KeyStates(), false, 4220);
            assert(preeditStr().empty());
            sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), true, 4250);
            assert(std::string(chewing_bopomofo_String_static(engine.context())).empty());
            assert(ic.commits.empty());

            // 9. Used Held: F + R ('+') + 2 ('@') -> release commits "+@"
            sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 5000);
            scheduleAfter(175, [&]() {
                sendKey(engine, entry, ic, FcitxKey_r, KeyStates(), false, 5200);
                sendKey(engine, entry, ic, FcitxKey_2, KeyStates(), false, 5220);
                assert(preeditStr() == "+@");
                sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), true, 5260);
                assert((ic.commits == std::vector<std::string>{"+@"}));
                ic.commits.clear();

                // 10. Existing composition ("ㄐ" from 'r') preserved across F-hold + R ('+')
                sendKey(engine, entry, ic, FcitxKey_r, KeyStates(), false, 7000);
                assert(std::string(chewing_bopomofo_String_static(engine.context())) == "ㄐ");
                sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), false, 7050);
                assert(preeditStr() == "ㄐㄑ");
                scheduleAfter(175, [&]() {
                    assert(preeditStr() == "ㄐ");
                    sendKey(engine, entry, ic, FcitxKey_r, KeyStates(), false, 7250);
                    assert(preeditStr() == "ㄐ+");
                    sendKey(engine, entry, ic, FcitxKey_f, KeyStates(), true, 7300);
                    resetEngine();
                    instance.eventLoop().exit();
                });
            });
        });
    });

    instance.eventLoop().exec();

    // Ensure isolated dictionary directory only (libchewing 0.6.0 creates sqlite eagerly; 0.11.0 lazily)
    assert(std::filesystem::exists(tempHome / "data/ai-chewing"));
    assert(!std::filesystem::exists(tempHome / "data/chewing"));
    assert(!std::filesystem::exists(tempHome / ".chewing"));

    std::cout << "PASS: all 10 Fcitx5 headless E2E F-hold cases passed\n";
    return 0;
}
