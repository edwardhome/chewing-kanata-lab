// SPDX-License-Identifier: MIT
#ifndef FCITX5_OLLAMA_H
#define FCITX5_OLLAMA_H

#include <cstdint>
#include <optional>
#include <string>

namespace chewing_kanata {

/**
 * @brief Bounded local-only Ollama protocol & loopback HTTP client.
 *
 * Security invariants (matching policy-core/src/ollama_protocol.rs):
 * - Loopback 127.0.0.1 only (never external hosts).
 * - Rejects cloud/remote models (remote_host, remote_model, "cloud" in name, non-gguf).
 * - Response size capped at 16 KiB.
 * - Never logs user input text.
 */
class OllamaLocalClient {
public:
    static constexpr size_t MAX_RESPONSE_BYTES = 16 * 1024;
    static constexpr uint16_t DEFAULT_PORT = 11434;

    static std::optional<std::string> selectLocalModel(const std::string &tagsJson,
                                                       const std::string &modelName);

    static std::optional<std::string> buildPredictionRequest(const std::string &verifiedModel,
                                                             const std::string &prefix,
                                                             bool isChinese,
                                                             bool disableThinking = false);

    static std::optional<std::string> extractPredictionContinuation(
        const std::string &chatResponseJson,
        const std::string &expectedModel,
        const std::string &originalPrefix,
        bool isChinese);

    /**
     * @brief Perform a bounded HTTP/1.1 request to 127.0.0.1:<port>.
     * Returns response body on HTTP 200, or std::nullopt on error/timeout/oversize.
     */
    static std::optional<std::string> loopbackRequest(uint16_t port,
                                                      const std::string &method,
                                                      const std::string &path,
                                                      const std::string &body = {},
                                                      int timeoutMs = 1500);
};

} // namespace chewing_kanata

#endif // FCITX5_OLLAMA_H
