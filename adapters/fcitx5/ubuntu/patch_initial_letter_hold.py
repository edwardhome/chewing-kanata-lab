"""Add a separate, context-bound Shift initial-letter hold timer."""

def apply(replace, p):
    replace('src/eim.h','    Option<bool> EnableShiftLetterEnglish{',
'''    Option<int, IntConstrain> InitialLetterHoldDelayMs{this, "InitialLetterHoldDelayMs",
        _("Initial letter hold delay (ms)"), 250, IntConstrain(100, 1000)};
    Option<bool> EnableShiftLetterEnglish{''')
    replace('src/eim.h','    void setInternalMode(InputContext *ic, int mode);',
'''    void startInitialLetterHold(InputContext *ic, KeySym key, uint32_t eventTime);
    void cancelInitialLetterHold();
    bool handleInitialLetterEvent(KeyEvent &event);
    void lowerInitialLetter();
    std::unique_ptr<EventSourceTime> initialLetterTimer_;
    TrackableObjectReference<InputContext> initialLetterIc_;
    uint64_t initialLetterGeneration_ = 0;
    KeySym initialLetterKey_ = FcitxKey_None;
    uint32_t initialLetterEventTime_ = 0;
    std::chrono::steady_clock::time_point initialLetterPressedAt_{};
    bool initialLetterLowered_ = false;
    void setInternalMode(InputContext *ic, int mode);''')
    replace('src/eim.cpp','ChewingEngine::~ChewingEngine() {',
            'ChewingEngine::~ChewingEngine() {\n    cancelInitialLetterHold();')
    for marker in ['void ChewingEngine::populateConfig() {','void ChewingEngine::reloadConfig() {',
                   'void ChewingEngine::doReset(InputContextEvent &event) {']:
        replace('src/eim.cpp',marker,marker+'\n    cancelInitialLetterHold();')
    replace('src/eim.cpp','    if (chewing_get_ChiEngMode(context_.get()) == mode) return;',
        '    if (chewing_get_ChiEngMode(context_.get()) == mode) return;\n    cancelInitialLetterHold();')
    replace('src/eim.cpp','''            type, EventWatcherPhase::PreInputMethod, [this](Event &event) {
                if (doubleShiftIc_.get() ==''',
'''            type, EventWatcherPhase::PreInputMethod, [this](Event &event) {
                if (initialLetterIc_.get() == static_cast<InputContextEvent &>(event).inputContext())
                    cancelInitialLetterHold();
                if (doubleShiftIc_.get() ==''')
    replace('src/eim.cpp','    activeProgram_ = inputContext->program();',
        '    cancelInitialLetterHold();\n    activeProgram_ = inputContext->program();')
    replace('src/eim.cpp','''void ChewingEngine::deactivate(const InputMethodEntry &entry,
                               InputContextEvent &event) {''',
'''void ChewingEngine::deactivate(const InputMethodEntry &entry,
                               InputContextEvent &event) {
    cancelInitialLetterHold();''')
    replace('src/eim.cpp','''            asciiComp_ = chewing_kanata::ASCIIComposition(initial, lexicon_);
            updateUI(ic);''',
'''            asciiComp_ = chewing_kanata::ASCIIComposition(initial, lexicon_);
            startInitialLetterHold(ic, sym, static_cast<uint32_t>(keyEvent.time()));
            updateUI(ic);''')
    replace('src/eim.cpp','void ChewingEngine::observeDoubleShift(KeyEvent &event) {',
'''void ChewingEngine::cancelInitialLetterHold() {
    ++initialLetterGeneration_;
    initialLetterTimer_.reset();
    initialLetterIc_ = {};
    initialLetterKey_ = FcitxKey_None;
    initialLetterLowered_ = false;
}

void ChewingEngine::startInitialLetterHold(InputContext *ic, KeySym key, uint32_t eventTime) {
    cancelInitialLetterHold();
    initialLetterKey_ = key;
    initialLetterIc_ = ic->watch();
    initialLetterEventTime_ = eventTime;
    initialLetterPressedAt_ = std::chrono::steady_clock::now();
    const uint64_t generation = initialLetterGeneration_;
    const uint64_t deadline = now(CLOCK_MONOTONIC) + static_cast<uint64_t>(*config_.InitialLetterHoldDelayMs) * 1000ULL;
    // sd-event accuracy 0 permits a 250 ms delay; use the same 1 ms budget as F hold.
    initialLetterTimer_ = instance_->eventLoop().addTimeEvent(CLOCK_MONOTONIC, deadline, 1000ULL,
        [this, generation](EventSourceTime *, uint64_t) {
            if (generation == initialLetterGeneration_) lowerInitialLetter();
            return false;
        });
}

void ChewingEngine::lowerInitialLetter() {
    auto *ic = initialLetterIc_.get();
    if (initialLetterLowered_ || !ic || !ic->hasFocus() ||
        instance_->inputMethodEngine(ic) != this || !*config_.EnableShiftLetterEnglish ||
        ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive) ||
        chewing_get_ChiEngMode(context_.get()) != CHINESE_MODE ||
        initialLetterKey_ < FcitxKey_A || initialLetterKey_ > FcitxKey_Z ||
        asciiComp_.raw() != std::string(1, static_cast<char>(initialLetterKey_)) ||
        asciiComp_.cursor() != 1 || asciiComp_.selectedIndex() != 0 ||
        fHold_.ownsKeyUp() || fHold_.phase() != chewing_kanata::FHoldPhase::Idle) return;
    const char lowercase = static_cast<char>(initialLetterKey_ - FcitxKey_A + 'a');
    asciiComp_ = chewing_kanata::ASCIIComposition(std::string(1, lowercase), lexicon_);
    initialLetterLowered_ = true;
    { std::lock_guard<std::mutex> lock(ollamaMutex_);
      ++ollamaGeneration_; ollamaSuggestion_.clear(); }
    updateUI(ic);
}

bool ChewingEngine::handleInitialLetterEvent(KeyEvent &event) {
    if (initialLetterKey_ == FcitxKey_None) return false;
    auto *ic = event.inputContext();
    if (ic != initialLetterIc_.get() || !ic->hasFocus() ||
        instance_->inputMethodEngine(ic) != this ||
        ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive) ||
        chewing_get_ChiEngMode(context_.get()) != CHINESE_MODE) {
        cancelInitialLetterHold(); return false;
    }
    auto sym = event.origKey().sym();
    // Shift may be released before the letter; the physical letter is still held.
    if (event.isRelease() && (sym == FcitxKey_Shift_L || sym == FcitxKey_Shift_R)) return false;
    if (sym >= FcitxKey_a && sym <= FcitxKey_z) sym = static_cast<KeySym>(sym - FcitxKey_a + FcitxKey_A);
    if (sym != initialLetterKey_ || event.origKey().states().testAny(
        KeyStates{KeyState::Ctrl, KeyState::Alt, KeyState::Super, KeyState::Meta, KeyState::Hyper})) {
        if (!event.isRelease()) cancelInitialLetterHold();
        return false;
    }
    const uint64_t elapsed = initialLetterEventTime_ && event.time() ?
        static_cast<uint32_t>(event.time()) - initialLetterEventTime_ :
        static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now() - initialLetterPressedAt_).count());
    if (elapsed >= static_cast<uint64_t>(*config_.InitialLetterHoldDelayMs)) lowerInitialLetter();
    if (event.isRelease()) cancelInitialLetterHold();
    // Consume held-letter autorepeat and matching release. Never append duplicate letters.
    event.filterAndAccept();
    return true;
}

void ChewingEngine::observeDoubleShift(KeyEvent &event) {
    if (handleInitialLetterEvent(event)) return;''')
    with (p/'po/zh_TW.po').open('a') as out:
        out.write('\nmsgid "Initial letter hold delay (ms)"\nmsgstr "首字母長按轉小寫（毫秒）"\n')
