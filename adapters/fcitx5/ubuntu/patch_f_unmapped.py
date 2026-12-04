"""Resolve an F gesture before forwarding an unmapped original key, like Windows."""

def apply(replace):
    replace('src/eim.cpp','''        // Active Held F-layer
        if (keyEvent.key().check(FcitxKey_BackSpace)) {''',
'''        // Active Held F-layer: Backspace belongs to the layer only while it has symbols.
        if (keyEvent.key().check(FcitxKey_BackSpace) && !fBuffer_.symbols().empty()) {''')
    replace('src/eim.cpp','''        keyEvent.filterAndAccept();
        return;
    }

    if (handleShiftLetterEnglish(keyEvent)) {''',
'''        // Empty or absent mapping means the original key, not a swallowed key.
        // Resolve the old gesture exactly once before ordinary input resumes.
        const bool usedLayer = fHold_.layerUsed();
        invalidateFHoldTimer();
        fPreviewActive_ = false;
        fPreviewText_.clear();
        fHold_.handle(chewing_kanata::FHoldEventType::ObservedRelease);
        if (usedLayer) {
            commitFLayerSymbols(ic);
        } else if (!fReusesReading_) {
            replayFTap(ic);
        }
        fReusesReading_ = false;
        fBuffer_.clear();
        processNormalKeyEvent(entry, keyEvent);
        if (!keyEvent.filtered()) updateUI(ic);
        return;
    }

    if (handleShiftLetterEnglish(keyEvent)) {''')
