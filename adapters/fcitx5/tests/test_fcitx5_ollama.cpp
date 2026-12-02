// SPDX-License-Identifier: MIT
#include "fcitx5_ollama.h"

#include <cassert>
#include <iostream>

using namespace chewing_kanata;

static void testLocalModelSelectionSecurity() {
    const std::string tags = R"({
        "models": [
            {"name": "qwen2.5:3b", "size": 123456, "details": {"format": "gguf"}},
            {"name": "cloud-model:latest", "size": 123456, "details": {"format": "gguf"}},
            {"name": "remote:latest", "size": 123456, "details": {"format": "gguf"}, "remote_host": "https://evil.example"}
        ]
    })";
    assert(OllamaLocalClient::selectLocalModel(tags, "qwen2.5:3b") == "qwen2.5:3b");
    assert(!OllamaLocalClient::selectLocalModel(tags, "cloud-model:latest").has_value());
    assert(!OllamaLocalClient::selectLocalModel(tags, "remote:latest").has_value());
    assert(!OllamaLocalClient::selectLocalModel(tags, "nonexistent").has_value());
}

static void testPredictionRequestAndResponseExtraction() {
    auto req = OllamaLocalClient::buildPredictionRequest("qwen2.5:3b", "今天天氣", true, true);
    assert(req.has_value());
    assert(req->find("\"think\":false") != std::string::npos);

    const std::string chatResp = R"({
        "model": "qwen2.5:3b",
        "done": true,
        "message": {
            "role": "assistant",
            "content": "{\"suggestions\":[\"今天天氣真好\"]}"
        }
    })";
    auto cont = OllamaLocalClient::extractPredictionContinuation(
        chatResp, "qwen2.5:3b", "今天天氣", true);
    assert(cont == "真好");

    // Rejects remote_host, wrong prefix, or tool_calls
    const std::string badResp = R"({
        "model": "qwen2.5:3b",
        "done": true,
        "remote_host": "1.2.3.4",
        "message": {"role": "assistant", "content": "{\"suggestions\":[\"今天天氣真好\"]}"}
    })";
    assert(!OllamaLocalClient::extractPredictionContinuation(
        badResp, "qwen2.5:3b", "今天天氣", true).has_value());
}

int main() {
    testLocalModelSelectionSecurity();
    testPredictionRequestAndResponseExtraction();
    std::cout << "All 2 Fcitx5 Ollama protocol test suites passed." << std::endl;
    return 0;
}
