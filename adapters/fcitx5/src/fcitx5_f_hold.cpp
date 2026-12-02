// SPDX-License-Identifier: MIT
#include "fcitx5_f_hold.h"

#include <algorithm>
#include <limits>

namespace chewing_kanata {

namespace {

constexpr size_t MAX_COMPOSITION_CHARS = 256;

bool isValidUtf8AndCount(const std::string &s, size_t &outCount, bool &hasControl) {
    outCount = 0;
    hasControl = false;
    size_t i = 0;
    const size_t n = s.size();
    while (i < n) {
        uint8_t b0 = static_cast<uint8_t>(s[i]);
        uint32_t cp = 0;
        size_t len = 0;
        if (b0 < 0x80) {
            cp = b0;
            len = 1;
        } else if ((b0 & 0xE0) == 0xC0 && i + 1 < n) {
            uint8_t b1 = static_cast<uint8_t>(s[i + 1]);
            if ((b1 & 0xC0) != 0x80) return false;
            cp = ((b0 & 0x1F) << 6) | (b1 & 0x3F);
            if (cp < 0x80) return false;
            len = 2;
        } else if ((b0 & 0xF0) == 0xE0 && i + 2 < n) {
            uint8_t b1 = static_cast<uint8_t>(s[i + 1]);
            uint8_t b2 = static_cast<uint8_t>(s[i + 2]);
            if ((b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80) return false;
            cp = ((b0 & 0x0F) << 12) | ((b1 & 0x3F) << 6) | (b2 & 0x3F);
            if (cp < 0x800 || (cp >= 0xD800 && cp <= 0xDFFF)) return false;
            len = 3;
        } else if ((b0 & 0xF8) == 0xF0 && i + 3 < n) {
            uint8_t b1 = static_cast<uint8_t>(s[i + 1]);
            uint8_t b2 = static_cast<uint8_t>(s[i + 2]);
            uint8_t b3 = static_cast<uint8_t>(s[i + 3]);
            if ((b1 & 0xC0) != 0x80 || (b2 & 0xC0) != 0x80 || (b3 & 0xC0) != 0x80) {
                return false;
            }
            cp = ((b0 & 0x07) << 18) | ((b1 & 0x3F) << 12) | ((b2 & 0x3F) << 6) | (b3 & 0x3F);
            if (cp < 0x10000 || cp > 0x10FFFF) return false;
            len = 4;
        } else {
            return false;
        }
        if (cp < 0x20 || (cp >= 0x7F && cp <= 0x9F)) {
            hasControl = true;
        }
        ++outCount;
        i += len;
    }
    return true;
}

void popLastUtf8Char(std::string &s) {
    if (s.empty()) return;
    size_t i = s.size() - 1;
    while (i > 0 && (static_cast<uint8_t>(s[i]) & 0xC0) == 0x80) {
        --i;
    }
    s.erase(i);
}

struct DefaultRow {
    uint16_t vk;
    const char *output;
};

// Authoritative QWERTY F-layer table from Windows chewing_tip_core/src/f_layer.rs
constexpr DefaultRow kDefaultFLayerRows[] = {
    {27, "`"},   // Esc
    {192, "`"},  // `
    {49, "!"},   // 1
    {50, "@"},   // 2
    {51, "#"},   // 3
    {52, "$"},   // 4
    {53, "%"},   // 5
    {54, "^"},   // 6
    {55, "&"},   // 7
    {56, "~"},   // 8
    {57, "("},   // 9
    {48, ")"},   // 0
    {189, "_"},  // -
    {187, "'"},  // =
    {81, "/"},   // Q
    {87, "*"},   // W
    {69, "-"},   // E
    {82, "+"},   // R
    {89, "7"},   // Y
    {85, "8"},   // U
    {73, "9"},   // I
    {79, "{"},   // O
    {80, "}"},   // P
    {219, "["},  // [
    {221, "]"},  // ]
    {220, "\\"}, // backslash
    {65, "<"},   // A
    {83, ">"},   // S
    {68, "="},   // D
    {71, ">"},   // G
    {72, "4"},   // H
    {74, "5"},   // J
    {75, "6"},   // K
    {76, ":"},   // L
    {186, ";"},  // ;
    {222, "\""}, // '
    {90, "'"},   // Z
    {88, "|"},   // X
    {66, "°"},   // B
    {78, "1"},   // N
    {77, "2"},   // M
    {188, "3"},  // ,
    {190, "."},  // .
    {191, "?"},  // /
    {32, "0"},   // Space
    {84, ""},    // T (unmapped by default)
    {67, ""},    // C (unmapped by default)
    {86, ""},    // V (unmapped by default)
};

} // namespace

uint64_t FHoldGesture::clampedDelayMs(uint64_t ms) {
    return std::clamp(ms, MIN_DELAY_MS, MAX_DELAY_MS);
}

FHoldGesture::FHoldGesture(uint64_t delayMs)
    : delayMs_(clampedDelayMs(delayMs)) {}

std::vector<FHoldEffect> FHoldGesture::handle(FHoldEventType event,
                                              bool eligible,
                                              bool repeating,
                                              uint64_t elapsedMs) {
    switch (event) {
    case FHoldEventType::Press: {
        if (phase_ != FHoldPhase::Idle || (repeating && ownsKeyUp_)) {
            return {FHoldEffect::Consume};
        }
        if (!eligible || repeating) {
            return {};
        }
        phase_ = FHoldPhase::Pending;
        layerUsed_ = false;
        ownsKeyUp_ = true;
        return {FHoldEffect::Schedule, FHoldEffect::Consume};
    }
    case FHoldEventType::ObservedRelease: {
        bool owned = ownsKeyUp_;
        auto effects = handle(FHoldEventType::Release);
        ownsKeyUp_ = owned;
        return effects;
    }
    case FHoldEventType::Release: {
        bool owned = ownsKeyUp_;
        ownsKeyUp_ = false;
        FHoldPhase previous = phase_;
        phase_ = FHoldPhase::Idle;
        switch (previous) {
        case FHoldPhase::Pending:
            return {FHoldEffect::Invalidate, FHoldEffect::ReplayTap, FHoldEffect::Consume};
        case FHoldPhase::Held: {
            std::vector<FHoldEffect> effects = {
                FHoldEffect::Invalidate,
                FHoldEffect::EndLayer,
            };
            if (!layerUsed_) {
                effects.push_back(FHoldEffect::ReplayTap);
            }
            effects.push_back(FHoldEffect::Consume);
            return effects;
        }
        case FHoldPhase::Idle:
            if (owned) {
                return {FHoldEffect::Consume};
            }
            return {};
        }
        return {};
    }
    case FHoldEventType::LayerCommand:
        if (phase_ == FHoldPhase::Held) {
            layerUsed_ = true;
        }
        return {};
    case FHoldEventType::OtherKey:
        if (phase_ != FHoldPhase::Pending) {
            return {};
        }
        phase_ = FHoldPhase::Idle;
        return {FHoldEffect::Invalidate, FHoldEffect::ReplayTap};
    case FHoldEventType::Elapsed:
        if (phase_ == FHoldPhase::Pending && elapsedMs > delayMs_) {
            return handle(FHoldEventType::Timeout);
        }
        return {};
    case FHoldEventType::Timeout:
        if (phase_ != FHoldPhase::Pending) {
            return {};
        }
        phase_ = FHoldPhase::Held;
        return {FHoldEffect::BeginLayer};
    case FHoldEventType::Cancel: {
        ownsKeyUp_ = false;
        FHoldPhase previous = phase_;
        phase_ = FHoldPhase::Idle;
        if (previous == FHoldPhase::Held) {
            return {FHoldEffect::Invalidate, FHoldEffect::EndLayer};
        }
        return {FHoldEffect::Invalidate};
    }
    }
    return {};
}

void FCompositionBuffer::append(const std::string &symbol) {
    if (symbol.empty()) {
        return;
    }
    size_t addCount = 0;
    bool addCtrl = false;
    if (!isValidUtf8AndCount(symbol, addCount, addCtrl) || addCtrl || addCount == 0) {
        return;
    }
    size_t curCount = 0;
    bool curCtrl = false;
    if (!isValidUtf8AndCount(symbols_, curCount, curCtrl)) {
        return;
    }
    if (curCount + addCount > MAX_COMPOSITION_CHARS) {
        return;
    }
    symbols_ += symbol;
    layerUsed_ = true;
}

void FCompositionBuffer::backspace() {
    if (symbols_.empty()) {
        return;
    }
    popLastUtf8Char(symbols_);
    // layerUsed_ intentionally remains true once set.
}

void FCompositionBuffer::clear() {
    symbols_.clear();
    layerUsed_ = false;
}

bool ordinaryKeyBeforeDeadline(bool held,
                               uint64_t receivedElapsedMs,
                               uint64_t delayMs,
                               bool hasPressTime,
                               uint32_t pressTimeMs,
                               bool hasKeyTime,
                               uint32_t keyTimeMs,
                               bool layerUsed) {
    if (layerUsed) {
        return false;
    }
    if (hasPressTime && hasKeyTime) {
        uint32_t elapsed = keyTimeMs - pressTimeMs;
        if (elapsed <= static_cast<uint32_t>(std::numeric_limits<int32_t>::max())) {
            return static_cast<uint64_t>(elapsed) <= delayMs;
        }
    }
    return !held && receivedElapsedMs <= delayMs;
}

bool canStartPhoneticSafeChord(uint16_t vk, bool nativeChinese,
                               bool standardLayout, bool asciiComposition,
                               bool fIsDown, bool hasOutput,
                               bool repeating, bool hasModifiers) {
    return nativeChinese && standardLayout && !asciiComposition && fIsDown &&
           hasOutput && !repeating && !hasModifiers && vk != 0x55 && vk != 0x4D;
}

FLayerMappingSnapshot FLayerMappingSnapshot::defaults(
    const std::unordered_map<uint16_t, std::string> &overrides) {
    FLayerMappingSnapshot snap;
    for (const auto &row : kDefaultFLayerRows) {
        if (row.output[0] != '\0') {
            snap.table_[row.vk] = row.output;
        }
    }
    for (const auto &[vk, out] : overrides) {
        bool validKey = false;
        for (const auto &row : kDefaultFLayerRows) {
            if (row.vk == vk) {
                validKey = true;
                break;
            }
        }
        if (!validKey) continue;
        if (out.empty()) {
            snap.table_.erase(vk);
        } else {
            size_t count = 0;
            bool ctrl = false;
            if (isValidUtf8AndCount(out, count, ctrl) && !ctrl && count <= 1) {
                snap.table_[vk] = out;
            }
        }
    }
    return snap;
}

std::optional<std::string> FLayerMappingSnapshot::resolve(uint16_t vk) const {
    auto it = table_.find(vk);
    if (it == table_.end() || it->second.empty()) {
        return std::nullopt;
    }
    return it->second;
}

uint16_t FLayerMappingSnapshot::keySymToQwertyVk(uint32_t keysym) {
    // X11 / Fcitx5 KeySym constants (fcitx-utils/keysymgen.h)
    if (keysym >= 0x0061 && keysym <= 0x007A) { // 'a'..'z'
        return static_cast<uint16_t>(keysym - 0x20); // 'A'..'Z'
    }
    if (keysym >= 0x0041 && keysym <= 0x005A) { // 'A'..'Z'
        return static_cast<uint16_t>(keysym);
    }
    if (keysym >= 0x0030 && keysym <= 0x0039) { // '0'..'9'
        return static_cast<uint16_t>(keysym);
    }
    switch (keysym) {
    case 0xFF1B: // FcitxKey_Escape
        return 27;
    case 0x0020: // FcitxKey_space
        return 32;
    case 0x0060: // FcitxKey_grave
    case 0x007E: // FcitxKey_asciitilde
        return 192;
    case 0x002D: // FcitxKey_minus
    case 0x005F: // FcitxKey_underscore
        return 189;
    case 0x003D: // FcitxKey_equal
    case 0x002B: // FcitxKey_plus
        return 187;
    case 0x005B: // FcitxKey_bracketleft
    case 0x007B: // FcitxKey_braceleft
        return 219;
    case 0x005D: // FcitxKey_bracketright
    case 0x007D: // FcitxKey_braceright
        return 221;
    case 0x005C: // FcitxKey_backslash
    case 0x007C: // FcitxKey_bar
        return 220;
    case 0x003B: // FcitxKey_semicolon
    case 0x003A: // FcitxKey_colon
        return 186;
    case 0x0027: // FcitxKey_apostrophe
    case 0x0022: // FcitxKey_quotedbl
        return 222;
    case 0x002C: // FcitxKey_comma
    case 0x003C: // FcitxKey_less
        return 188;
    case 0x002E: // FcitxKey_period
    case 0x003E: // FcitxKey_greater
        return 190;
    case 0x002F: // FcitxKey_slash
    case 0x003F: // FcitxKey_question
        return 191;
    default:
        return 0;
    }
}

} // namespace chewing_kanata
