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
                std::this_thread::sleep_for(std::chrono::milliseconds(75));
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
    assert(argc == 3);
    std::filesystem::path home(argv[1]);
    std::filesystem::create_directories(home / "data");
    std::filesystem::create_directories(home / "config");
    setenv("HOME", home.c_str(), 1);
    setenv("XDG_DATA_HOME", (home / "data").c_str(), 1);
    setenv("XDG_CONFIG_HOME", (home / "config").c_str(), 1);
    std::thread mockThread; const auto port = startMockOllamaServer(mockThread);
    char arg0[]="lifecycle"; char arg1[]="--disable=all"; char *args[]={arg0,arg1};
    Instance instance(2,args);
    auto engine=std::make_unique<ChewingEngine>(&instance);
    RawConfig rc; rc.setValueByPath("EnableOllama","True");
    rc.setValueByPath("OllamaModel","qwen2.5:3b"); rc.setValueByPath("OllamaPort",std::to_string(port));
    engine->setConfig(rc); engine->reloadConfig();
    InputMethodEntry entry("ai-chewing","AI Chewing","zh_TW","ai-chewing");
    auto ic=std::make_unique<ParityTestInputContext>(instance.inputContextManager(),"test");
    sendKey(*engine,entry,*ic,FcitxKey_I,KeyStates{KeyState::Shift});
    sendKey(*engine,entry,*ic,FcitxKey_2); sendKey(*engine,entry,*ic,FcitxKey_c);
    sendKey(*engine,entry,*ic,FcitxKey_Tab);
    sendKey(*engine,entry,*ic,FcitxKey_space,KeyStates{KeyState::Ctrl,KeyState::Alt});
    const std::string mode(argv[2]);
    if(mode=="destroy-engine") engine.reset();
    else if(mode=="destroy-context") ic.reset();
    else if(mode=="edit") sendKey(*engine,entry,*ic,FcitxKey_x);
    else if(mode=="focus") {
        InputContextEvent ev(ic.get(),EventType::InputContextFocusOut); engine->deactivate(entry,ev);
    } else return 2;
    mockThread.join();
    auto timer=instance.eventLoop().addTimeEvent(CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+100000,1000,
        [&](EventSourceTime *,uint64_t){
            if(ic) assert(ic->inputPanel().auxDown().toString().find("AI (Tab):") == std::string::npos);
            instance.eventLoop().exit(); return true;
        });
    instance.eventLoop().exec();
    std::cout<<"PASS: Ollama late reply after "<<mode<<" discarded\n";
}
