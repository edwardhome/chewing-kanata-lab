// SPDX-License-Identifier: MIT
#include "fcitx5_f_hold.h"

#include <cassert>
#include <iostream>
#include <vector>

using namespace chewing_kanata;

static void testDelayClampingAndDefaults() {
    FHoldGesture def;
    assert(def.delayMs() == FHoldGesture::DEFAULT_DELAY_MS);
    assert(def.phase() == FHoldPhase::Idle);
    assert(!def.ownsKeyUp());

    assert(FHoldGesture(50).delayMs() == FHoldGesture::MIN_DELAY_MS);
    assert(FHoldGesture(2000).delayMs() == FHoldGesture::MAX_DELAY_MS);
    assert(FHoldGesture(300).delayMs() == 300);
}

static void testStrictBoundaryElapsedVsDelay() {
    for (uint64_t ms : {100ULL, 150ULL, 250ULL, 1000ULL}) {
        FHoldGesture gLess(ms);
        auto effPress = gLess.handle(FHoldEventType::Press, true, false);
        assert((effPress == std::vector<FHoldEffect>{FHoldEffect::Schedule, FHoldEffect::Consume}));
        assert(gLess.phase() == FHoldPhase::Pending);
        assert(gLess.handle(FHoldEventType::Elapsed, true, false, ms - 1).empty());
        assert(gLess.phase() == FHoldPhase::Pending);

        FHoldGesture gEq(ms);
        gEq.handle(FHoldEventType::Press, true, false);
        assert(gEq.handle(FHoldEventType::Elapsed, true, false, ms).empty());
        assert(gEq.phase() == FHoldPhase::Pending);

        FHoldGesture gGt(ms);
        gGt.handle(FHoldEventType::Press, true, false);
        auto effGt = gGt.handle(FHoldEventType::Elapsed, true, false, ms + 1);
        assert((effGt == std::vector<FHoldEffect>{FHoldEffect::BeginLayer}));
        assert(gGt.phase() == FHoldPhase::Held);
        assert(gGt.ownsKeyUp());

        auto effRel = gGt.handle(FHoldEventType::Release);
        assert((effRel == std::vector<FHoldEffect>{
            FHoldEffect::Invalidate, FHoldEffect::EndLayer, FHoldEffect::ReplayTap, FHoldEffect::Consume
        }));
        assert(gGt.phase() == FHoldPhase::Idle);
        assert(!gGt.ownsKeyUp());
        assert(gGt.handle(FHoldEventType::Release).empty());
    }
}

static void testPreDeadlineOtherKeyAndNoReactivation() {
    FHoldGesture g(150);
    g.handle(FHoldEventType::Press, true, false);
    g.handle(FHoldEventType::Elapsed, true, false, 150);
    auto effOther = g.handle(FHoldEventType::OtherKey);
    assert((effOther == std::vector<FHoldEffect>{FHoldEffect::Invalidate, FHoldEffect::ReplayTap}));
    assert(g.phase() == FHoldPhase::Idle);
    assert(g.ownsKeyUp());

    // Late timeout/elapsed/repeat must not reactivate
    assert(g.handle(FHoldEventType::Elapsed, true, false, 300).empty());
    assert(g.handle(FHoldEventType::Timeout).empty());
    assert((g.handle(FHoldEventType::Press, true, true) == std::vector<FHoldEffect>{FHoldEffect::Consume}));
    assert(g.phase() == FHoldPhase::Idle);

    // Physical release consumes ownership without replaying F again
    assert((g.handle(FHoldEventType::Release) == std::vector<FHoldEffect>{FHoldEffect::Consume}));
    assert(!g.ownsKeyUp());
}

static void testUsedLayerSuppressesReplayAndSurvivesBackspaceToEmpty() {
    FHoldGesture g(150);
    g.handle(FHoldEventType::Press, true, false);
    g.handle(FHoldEventType::Elapsed, true, false, 151);
    assert(g.phase() == FHoldPhase::Held);
    g.handle(FHoldEventType::LayerCommand);
    auto effRel = g.handle(FHoldEventType::Release);
    assert((effRel == std::vector<FHoldEffect>{
        FHoldEffect::Invalidate, FHoldEffect::EndLayer, FHoldEffect::Consume
    }));

    FCompositionBuffer buf;
    assert(!buf.layerUsed());
    buf.append("");
    buf.append("\n");
    buf.append(std::string(257, 'x'));
    buf.backspace();
    assert(!buf.layerUsed());
    assert(buf.symbols().empty());

    buf.append("+");
    assert(buf.layerUsed());
    assert(buf.symbols() == "+");
    buf.backspace();
    assert(buf.symbols().empty());
    assert(buf.layerUsed());
    buf.backspace();
    assert(buf.layerUsed());
}

static void testCancelNeverReplays() {
    for (bool used : {false, true}) {
        FHoldGesture g(150);
        g.handle(FHoldEventType::Press, true, false);
        g.handle(FHoldEventType::Elapsed, true, false, 151);
        if (used) {
            g.handle(FHoldEventType::LayerCommand);
        }
        auto effCancel = g.handle(FHoldEventType::Cancel);
        assert((effCancel == std::vector<FHoldEffect>{FHoldEffect::Invalidate, FHoldEffect::EndLayer}));
        assert(g.phase() == FHoldPhase::Idle);
        assert(!g.ownsKeyUp());
        assert(g.handle(FHoldEventType::Release).empty());
    }
}

static void testPreDeadlineDeliveryOrderGuard() {
    assert(ordinaryKeyBeforeDeadline(true, 250, 150, true, 1000, true, 1149, false));
    assert(ordinaryKeyBeforeDeadline(true, 250, 150, true, 1000, true, 1150, false));
    assert(!ordinaryKeyBeforeDeadline(true, 250, 150, true, 1000, true, 1151, false));
    assert(!ordinaryKeyBeforeDeadline(true, 250, 150, true, 1000, true, 1100, true));
}

static void testQwertySnapshotMapping() {
    auto snap = FLayerMappingSnapshot::defaults();
    assert(snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk('r')) == "+");
    assert(snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk('u')) == "8");
    assert(snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk('m')) == "2");
    assert(snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk('b')) == "°");
    assert(snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk(0xFF1B)) == "`");
    assert(snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk(0x0020)) == "0");
    assert(!snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk('t')).has_value());
    assert(!snap.resolve(FLayerMappingSnapshot::keySymToQwertyVk('f')).has_value());
}

static void testPhoneticSafeChords() {
    auto snap = FLayerMappingSnapshot::defaults();
    for (uint16_t vk : {0x32, 0x52, 0x4A, 0x1B, 0x20}) {
        assert(canStartPhoneticSafeChord(vk, true, true, false, true,
                                        snap.resolve(vk).has_value(), false, false));
    }
    for (uint16_t vk : {0x55, 0x4D}) {
        assert(!canStartPhoneticSafeChord(vk, true, true, false, true, true, false, false));
    }
    assert(!canStartPhoneticSafeChord(0x52, false, true, false, true, true, false, false));
    assert(!canStartPhoneticSafeChord(0x52, true, false, false, true, true, false, false));
    assert(!canStartPhoneticSafeChord(0x52, true, true, true, true, true, false, false));
    assert(!canStartPhoneticSafeChord(0x52, true, true, false, false, true, false, false));
    assert(!canStartPhoneticSafeChord(0x52, true, true, false, true, false, false, false));
    assert(!canStartPhoneticSafeChord(0x52, true, true, false, true, true, true, false));
    assert(!canStartPhoneticSafeChord(0x52, true, true, false, true, true, false, true));
}

int main() {
    testPhoneticSafeChords();
    testDelayClampingAndDefaults();
    testStrictBoundaryElapsedVsDelay();
    testPreDeadlineOtherKeyAndNoReactivation();
    testUsedLayerSuppressesReplayAndSurvivesBackspaceToEmpty();
    testCancelNeverReplays();
    testPreDeadlineDeliveryOrderGuard();
    testQwertySnapshotMapping();
    std::cout << "All 8 Fcitx5 F-hold contract test suites passed." << std::endl;
    return 0;
}
