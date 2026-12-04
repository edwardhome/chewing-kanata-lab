// SPDX-License-Identifier: MIT
#pragma once
#include <cstdint>

namespace chewing_kanata {
// Only clean, completed taps count. uint32 subtraction also handles X11 time wrap.
class DoubleShiftGesture {
public:
    void reset() { *this = {}; }
    void otherKey() { down_ = 0; armed_ = false; }
    bool shift(uint32_t key, bool release, bool repeat, bool disallowed,
               uint32_t time, bool eventClock, uint32_t interval, uint32_t tapLimit = 0) {
        if (clockKnown_ && eventClock_ != eventClock) reset();
        clockKnown_ = true;
        eventClock_ = eventClock;
        if (repeat || disallowed) { otherKey(); return false; }
        if (!release) {
            if (down_) { otherKey(); return false; }
            down_ = key;
            pressedAt_ = time;
            return false;
        }
        if (down_ != key) { otherKey(); return false; }
        down_ = 0;
        if (uint32_t(time - pressedAt_) > (tapLimit ? tapLimit : interval)) {
            armed_ = false;
            return false;
        }
        if (armed_ && uint32_t(time - releasedAt_) <= interval) {
            armed_ = false;
            return true;
        }
        armed_ = true;
        releasedAt_ = time;
        return false;
    }
private:
    uint32_t down_ = 0;
    uint32_t pressedAt_ = 0;
    uint32_t releasedAt_ = 0;
    bool armed_ = false;
    bool clockKnown_ = false;
    bool eventClock_ = false;
};
} // namespace chewing_kanata
