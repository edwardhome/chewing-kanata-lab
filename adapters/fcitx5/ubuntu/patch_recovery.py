"""Add a short-lived, composition-safe user-requested recovery gate."""

def apply(replace):
    replace("src/eim.h", "    void observeDoubleShift(KeyEvent &event);",
            "    void tryInputRecovery(KeyEvent &event);\n"
            "    std::string lastRecoveryRequest_;\n"
            "    void observeDoubleShift(KeyEvent &event);")
    replace("src/eim.cpp", "void ChewingEngine::observeDoubleShift(KeyEvent &event) {",
r"""void ChewingEngine::tryInputRecovery(KeyEvent &event) {
    if (event.isRelease()) return;
    std::string token;
    int64_t created = 0;
    try {
        const auto path = getAiChewingConfigDir() / "input-recovery.json";
        std::error_code error;
        if (std::filesystem::is_symlink(path, error) || error ||
            !std::filesystem::is_regular_file(path, error) || error) return;
        std::ifstream file(path);
        std::string data(1025, '\0');
        file.read(data.data(), data.size()); data.resize(file.gcount());
        auto document = chewing_kanata::parseJson(data, 1024);
        if (!document || !document->isObject()) return;
        auto version = document->get("version"), request = document->get("request_id"),
             time = document->get("created_at_ms");
        if (!version || version->asInt() != 1 || !request || !request->isString() ||
            !time || !time->isInt()) return;
        token = *request->asString();
        if (token.size() != 32 || token.find_first_not_of("0123456789abcdef") != std::string::npos) return;
        created = *time->asInt();
    } catch (...) { return; }
    if (token == lastRecoveryRequest_) return;
    const auto nowMs = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
    if (created <= 0 || created > nowMs || nowMs - created > 30000) {
        lastRecoveryRequest_ = token;
        return;
    }
    auto *ic = event.inputContext();
    if (!ic->hasFocus() || instance_->inputMethodEngine(ic) != this ||
        ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) return;
    const auto key = event.origKey();
    if (key.states().testAny(KeyStates{KeyState::Shift, KeyState::Ctrl, KeyState::Alt, KeyState::Super}) ||
        key.sym() == FcitxKey_Shift_L || key.sym() == FcitxKey_Shift_R ||
        key.sym() == FcitxKey_Control_L || key.sym() == FcitxKey_Control_R ||
        key.sym() == FcitxKey_Alt_L || key.sym() == FcitxKey_Alt_R ||
        key.sym() == FcitxKey_Super_L || key.sym() == FcitxKey_Super_R ||
        key.sym() == FcitxKey_Caps_Lock || key.sym() == FcitxKey_f || key.sym() == FcitxKey_F) return;
    if (*config_.EnableCapsLock &&
        key.states().test(KeyState::CapsLock) != *config_.LockChineseOnCapsLock) return;
    if (!canToggleInternalMode(ic)) return;
    const int shape = chewing_get_ShapeMode(context_.get());
    // Reset the existing editor only while empty. Keep its user-dictionary
    // handle alive: reconstructing it could race persistence on older backends.
    if (chewing_Reset(context_.get()) != 0) return;
    cancelInitialLetterHold();
    resetDoubleShift();
    cancelFHold(ic, false);
    populateConfig();
    chewing_set_ShapeMode(context_.get(), shape);
    chewing_set_ChiEngMode(context_.get(), CHINESE_MODE);
    { std::lock_guard<std::mutex> lock(ollamaMutex_);
      ++ollamaGeneration_; ollamaSuggestion_.clear(); }
    appRules_.manualOverride(appRuleGeneration_, activeProgram_, chewing_kanata::AppRuleMode::Bopomofo);
    lastRecoveryRequest_ = token;
    updateUI(ic);
    if (*config_.ShowNotification) instance_->showInputMethodInformation(ic);
}

void ChewingEngine::observeDoubleShift(KeyEvent &event) {
    tryInputRecovery(event);""")
