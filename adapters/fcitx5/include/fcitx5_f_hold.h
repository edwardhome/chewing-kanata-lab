// SPDX-License-Identifier: MIT
#ifndef FCITX5_F_HOLD_H
#define FCITX5_F_HOLD_H

#include <cstdint>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

namespace chewing_kanata {

enum class FHoldPhase {
    Idle,
    Pending,
    Held,
};

enum class FHoldEventType {
    Press,
    Release,
    ObservedRelease,
    OtherKey,
    LayerCommand,
    Timeout,
    Cancel,
    Elapsed,
};

enum class FHoldEffect {
    Schedule,
    Invalidate,
    ReplayTap,
    BeginLayer,
    EndLayer,
    Consume,
};

/**
 * @brief F-key hold & quick-symbol layer gesture state machine.
 *
 * Mirrors policy-core/src/f_hold.rs (FHoldGesture) contract:
 * - Press starts Pending and schedules a timer for delayMs + 1.
 * - Any OtherKey at or before the deadline cancels Pending and replays F once.
 * - Only elapsed > delayMs transitions Pending -> Held (BeginLayer).
 * - Unused Held release replays F once; used Held release does not.
 * - Cancel never replays F.
 */
class FHoldGesture {
public:
    static constexpr uint64_t DEFAULT_DELAY_MS = 150;
    static constexpr uint64_t MIN_DELAY_MS = 100;
    static constexpr uint64_t MAX_DELAY_MS = 1000;

    static uint64_t clampedDelayMs(uint64_t ms);

    explicit FHoldGesture(uint64_t delayMs = DEFAULT_DELAY_MS);

    FHoldPhase phase() const { return phase_; }
    bool ownsKeyUp() const { return ownsKeyUp_; }
    bool layerUsed() const { return layerUsed_; }
    uint64_t delayMs() const { return delayMs_; }

    std::vector<FHoldEffect> handle(FHoldEventType event,
                                    bool eligible = true,
                                    bool repeating = false,
                                    uint64_t elapsedMs = 0);

private:
    uint64_t delayMs_;
    FHoldPhase phase_ = FHoldPhase::Idle;
    bool ownsKeyUp_ = false;
    bool layerUsed_ = false;
};

/**
 * @brief Isolated F-layer symbol buffer that tracks whether the layer was used.
 *
 * Empty appends, control characters, oversized appends (>256 codepoints),
 * and backspaces on an empty buffer do NOT mark the layer as used.
 * Once marked used, deleting back to empty preserves layerUsed() == true.
 */
class FCompositionBuffer {
public:
    void append(const std::string &symbol);
    void backspace();
    void clear();

    bool layerUsed() const { return layerUsed_; }
    const std::string &symbols() const { return symbols_; }

private:
    std::string symbols_;
    bool layerUsed_ = false;
};

/**
 * @brief Guards pre-deadline typing against late-dispatched timer callbacks.
 *
 * Mirrors Windows f_preview::ordinary_key_before_deadline.
 */
bool ordinaryKeyBeforeDeadline(bool held,
                               uint64_t receivedElapsedMs,
                               uint64_t delayMs,
                               bool hasPressTime,
                               uint32_t pressTimeMs,
                               bool hasKeyTime,
                               uint32_t keyTimeMs,
                               bool layerUsed);

// Early chords are limited to unambiguous standard Chinese input.
bool canStartPhoneticSafeChord(uint16_t vk, bool nativeChinese,
                               bool standardLayout, bool asciiComposition,
                               bool fIsDown, bool hasOutput,
                               bool repeating, bool hasModifiers);

/**
 * @brief Immutable snapshot of QWERTY F-layer mappings for an active gesture.
 *
 * Matches crates/chewing_tip_core/src/f_layer.rs DEFAULTS.
 */
class FLayerMappingSnapshot {
public:
    static FLayerMappingSnapshot defaults(
        const std::unordered_map<uint16_t, std::string> &overrides = {});

    std::optional<std::string> resolve(uint16_t vk) const;

    /**
     * @brief Map X11/Fcitx5 KeySym to Windows-compatible QWERTY VK code.
     * Returns 0 if the keysym is not part of the F-layer table.
     */
    static uint16_t keySymToQwertyVk(uint32_t keysym);

private:
    std::unordered_map<uint16_t, std::string> table_;
};

} // namespace chewing_kanata

#endif // FCITX5_F_HOLD_H
