"""Keep F gestures inside the existing Shift-English composition."""

def apply(replace):
    replace('src/eim.cpp',
        'const bool eligible = !ic->inputPanel().candidateList() && asciiComp_.empty();',
        'const bool eligible = !ic->inputPanel().candidateList();')
    replace('src/eim.cpp',
        'fReusesReading_ = chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE &&',
        'fReusesReading_ = asciiComp_.empty() && chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE &&')
    replace('src/eim.cpp',
        'fPreviewText_ = fReusesReading_ ? std::string() : computeNativeFPreview();',
        'fPreviewText_ = !asciiComp_.empty() ? std::string("f") : (fReusesReading_ ? std::string() : computeNativeFPreview());')
    replace('src/eim.cpp', 'void ChewingEngine::replayFTap(InputContext *ic) {',
        '''
void ChewingEngine::replayFTap(InputContext *ic) {
    if (!asciiComp_.empty()) {
        asciiComp_.insert("f", lexicon_);
        return;
    }''')
    replace('src/eim.cpp',
        '''    auto *ctx = context_.get();
    const char *zuin = chewing_bopomofo_String_static(ctx);
    const bool hasActivePreedit =''',
        '''    if (!asciiComp_.empty()) {
        asciiComp_.insertLayerSymbols(syms, lexicon_);
        return;
    }
    auto *ctx = context_.get();
    const char *zuin = chewing_bopomofo_String_static(ctx);
    const bool hasActivePreedit =''')
    replace('src/eim.cpp',
        '''            fReusesReading_ = false;
            processNormalKeyEvent(entry, keyEvent);''',
        '''            fReusesReading_ = false;
            if (handleShiftLetterEnglish(keyEvent)) return;
            processNormalKeyEvent(entry, keyEvent);''')
    replace('src/eim.cpp',
        '''        fBuffer_.clear();
        processNormalKeyEvent(entry, keyEvent);''',
        '''        fBuffer_.clear();
        if (handleShiftLetterEnglish(keyEvent)) return;
        processNormalKeyEvent(entry, keyEvent);''')
    replace('src/eim.cpp',
        '''        if (auto mapped = fSnapshot_.resolve(vk)) {
            fBuffer_.append(*mapped);''',
        '''        if (auto mapped = fSnapshot_.resolve(vk)) {
            if (!asciiComp_.empty()) {
                auto preview = asciiComp_;
                if (!preview.insertLayerSymbols(fBuffer_.symbols() + *mapped, lexicon_)) {
                    keyEvent.filterAndAccept();
                    return;
                }
            }
            fBuffer_.append(*mapped);''')
    replace('src/eim.cpp',
        'const std::string asciiOverlay = asciiComp_.empty() ? std::string() : asciiComp_.display();',
        'const std::string asciiOverlay = asciiComp_.empty() ? std::string() : (fHold_.ownsKeyUp() ? asciiComp_.raw() : asciiComp_.display());')
    replace('src/eim.cpp',
        '''    if (!fOverlay.empty()) {
        preedit.append(fOverlay, {TextFormatFlag::HighLight, format});
    }
    if (!asciiOverlay.empty()) {
        preedit.append(asciiOverlay, {TextFormatFlag::HighLight, format});
    }''',
        '''    if (!asciiOverlay.empty()) {
        preedit.append(asciiOverlay, {TextFormatFlag::HighLight, format});
    }
    if (!fOverlay.empty()) {
        preedit.append(fOverlay, {TextFormatFlag::HighLight, format});
    }''')

    replace('src/eim.cpp',
        'keyEvent.key().check(FcitxKey_BackSpace) && !fBuffer_.symbols().empty()',
        'keyEvent.key().check(FcitxKey_BackSpace) && (!fBuffer_.symbols().empty() || !asciiComp_.empty())')
