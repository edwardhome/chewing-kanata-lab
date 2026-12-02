// SPDX-License-Identifier: MIT
// Headless E2E integration test for full Windows 1.3.1 parity on Fcitx5:
// App input rules, Shift+Letter engineering lexicon, custom F-layer override,
// and local loopback Ollama prediction.
#include "eim.h"

#include <arpa/inet.h>
#include <chewing.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputcontextmanager.h>
#include <fcitx/inputmethodentry.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>
#include <fcitx-config/rawconfig.h>
#include <fcitx-utils/event.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cassert>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

using namespace fcitx;

namespace {

class ParityTestInputContext final : public InputContext {
public:
    ParityTestInputContext(InputContextManager &manager, const std::string &prog)
        : InputContext(manager, prog) {
        created();
    }
    ~ParityTestInputContext() override { destroy(); }
    const char *frontend() const override { return "test"; }
    std::vector<std::string> commits;

protected:
    void commitStringImpl(const std::string &text) override { commits.push_back(text); }
    void deleteSurroundingTextImpl(int, unsigned int) override {}
    void forwardKeyImpl(const ForwardKeyEvent &) override {}
    void updatePreeditImpl() override {}
};

void sendKey(ChewingEngine &engine,
             const InputMethodEntry &entry,
             ParityTestInputContext &ic,
             KeySym sym,
             KeyStates states = KeyStates(),
             bool isRelease = false,
             int timeMs = 0) {
    KeyEvent ev(&ic, Key(sym, states), isRelease, timeMs);
    if (states == KeyStates{KeyState::Shift}) {
        ev.setKey(Key(sym));
    }
    engine.keyEvent(entry, ev);
}

uint16_t startMockOllamaServer(std::thread &outThread) {
    int srv = ::socket(AF_INET, SOCK_STREAM, 0);
    assert(srv >= 0);
    int opt = 1;
    ::setsockopt(srv, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = 0;
    assert(::bind(srv, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) == 0);
    socklen_t len = sizeof(addr);
    assert(::getsockname(srv, reinterpret_cast<sockaddr *>(&addr), &len) == 0);
    uint16_t port = ntohs(addr.sin_port);
    assert(::listen(srv, 4) == 0);

    outThread = std::thread([srv]() {
        for (int i = 0; i < 2; ++i) {
            int cli = ::accept(srv, nullptr, nullptr);
            if (cli < 0) break;
            char buf[4096];
            ssize_t n = ::recv(cli, buf, sizeof(buf) - 1, 0);
            if (n > 0) {
                buf[n] = '\0';
                std::string req(buf, static_cast<size_t>(n));
                std::string body;
                if (req.find("GET /api/tags") != std::string::npos) {
                    body = R"({"models":[{"name":"qwen2.5:3b","size":1234,"details":{"format":"gguf"}}]})";
                } else {
                    body = R"({"model":"qwen2.5:3b","done":true,"message":{"role":"assistant","content":"{\"suggestions\":[\"I²C bus\"]}"}})";
                }
                std::string resp =
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " +
                    std::to_string(body.size()) + "\r\n\r\n" + body;
                ::send(cli, resp.data(), resp.size(), 0);
            }
            ::close(cli);
        }
        ::close(srv);
    });
    return port;
}

} // namespace

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    std::filesystem::path tempHome(argv[1]);
    std::filesystem::create_directories(tempHome / "data/ai-chewing");
    std::filesystem::create_directories(tempHome / "config/ai-chewing");
    setenv("HOME", tempHome.c_str(), 1);
    setenv("XDG_DATA_HOME", (tempHome / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (tempHome / "config").c_str(), 1);

    // Prepare app-rules.json & f-layer.json override ('J' = 74 -> "λ")
    {
        std::ofstream ofs(tempHome / "config/ai-chewing/app-rules.json");
        ofs << R"({"version":1,"rules":[{"app_id":"code","display_name":"VS Code","mode":"english"},{"app_id":"firefox","display_name":"Firefox","mode":"bopomofo"}]})";
    }
    {
        std::ofstream ofs(tempHome / "config/ai-chewing/f-layer.json");
        ofs << R"({"74":"λ"})";
    }

    std::thread mockSrvThread;
    uint16_t ollamaPort = startMockOllamaServer(mockSrvThread);

    char arg0[] = "test-parity-e2e";
    char arg1[] = "--disable=all";
    char *fargv[] = {arg0, arg1};
    Instance instance(2, fargv);

    ChewingEngine engine(&instance);
    RawConfig rc;
    rc.setValueByPath("EnableAppInputRules", "True");
    rc.setValueByPath("EnableShiftLetterEnglish", "True");
    rc.setValueByPath("EnableEngineeringLexicon", "True");
    rc.setValueByPath("EnableOllama", "True");
    rc.setValueByPath("OllamaModel", "qwen2.5:3b");
    rc.setValueByPath("OllamaPort", std::to_string(ollamaPort));
    engine.setConfig(rc);
    engine.reloadConfig();

    InputMethodEntry entry("ai-chewing", "AI Chewing", "zh_TW", "ai-chewing");
    ParityTestInputContext icCode(instance.inputContextManager(), "/usr/bin/code");
    ParityTestInputContext icFirefox(instance.inputContextManager(), "firefox");

    // 1. App Input Rules: activate on "code" switches to SYMBOL_MODE (English)
    {
        InputContextEvent act(&icCode, EventType::InputContextFocusIn);
        engine.activate(entry, act);
    }
    assert(chewing_get_ChiEngMode(engine.context()) == SYMBOL_MODE);

    // Switch to "firefox" -> CHINESE_MODE
    {
        InputContextEvent act(&icFirefox, EventType::InputContextFocusIn);
        engine.activate(entry, act);
    }
    assert(chewing_get_ChiEngMode(engine.context()) == CHINESE_MODE);

    // 2. Shift+Letter English + Engineering Lexicon: Shift+I, '2', 'c', Tab -> "I²C"
    sendKey(engine, entry, icFirefox, FcitxKey_I, KeyStates{KeyState::Shift}, false, 100);
    assert(icFirefox.inputPanel().preedit().toString() == "I");
    sendKey(engine, entry, icFirefox, FcitxKey_2, KeyStates(), false, 110);
    sendKey(engine, entry, icFirefox, FcitxKey_c, KeyStates(), false, 120);
    assert(icFirefox.inputPanel().preedit().toString() == "I2c");
    sendKey(engine, entry, icFirefox, FcitxKey_Tab, KeyStates(), false, 130);
    assert(icFirefox.inputPanel().preedit().toString() == "I²C");

    // 3. Ollama local loopback prediction triggered on "I²C" (Ctrl+Alt+Space)
    sendKey(engine, entry, icFirefox, FcitxKey_space, KeyStates{KeyState::Ctrl, KeyState::Alt}, false, 140);

    // 4. Also test custom F-layer override ('J' -> "λ") via real EventLoop timer
    auto timer = instance.eventLoop().addTimeEvent(
        CLOCK_MONOTONIC, now(CLOCK_MONOTONIC) + 250 * 1000ULL, 1000ULL,
        [&](EventSourceTime *, uint64_t) {
            // Verify Ollama AuxDown arrived, accept with Tab
            assert(icFirefox.inputPanel().auxDown().toString() == "AI (Tab):  bus");
            sendKey(engine, entry, icFirefox, FcitxKey_Tab, KeyStates(), false, 300);
            assert(!icFirefox.commits.empty() && icFirefox.commits.back() == " bus");
            // Commit Shift+Letter composition with Return
            sendKey(engine, entry, icFirefox, FcitxKey_Return, KeyStates(), false, 310);
            assert(icFirefox.commits.back() == "I²C");

            // Test custom F-layer override 'J' -> "λ"
            sendKey(engine, entry, icFirefox, FcitxKey_f, KeyStates(), false, 400);
            auto t2 = instance.eventLoop().addTimeEvent(
                CLOCK_MONOTONIC, now(CLOCK_MONOTONIC) + 175 * 1000ULL, 1000ULL,
                [&](EventSourceTime *, uint64_t) {
                    sendKey(engine, entry, icFirefox, FcitxKey_j, KeyStates(), false, 600);
                    assert(icFirefox.inputPanel().preedit().toString() == "λ");
                    sendKey(engine, entry, icFirefox, FcitxKey_f, KeyStates(), true, 620);
                    assert(icFirefox.commits.back() == "λ");
                    instance.eventLoop().exit();
                    return true;
                });
            (void)t2.release(); // owned until exit in test
            return true;
        });

    instance.eventLoop().exec();
    mockSrvThread.join();

    // Ensure isolated dictionary directory only (libchewing 0.6.0 creates sqlite eagerly; 0.11.0 lazily)
    assert(std::filesystem::exists(tempHome / "data/ai-chewing"));
    assert(!std::filesystem::exists(tempHome / "data/chewing"));
    assert(!std::filesystem::exists(tempHome / ".chewing"));

    std::cout << "PASS: all Windows 1.3.1 parity E2E cases passed on Fcitx5\n";
    return 0;
}
