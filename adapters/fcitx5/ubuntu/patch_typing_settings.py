"""Apply portable Windows typing preferences to the generated Fcitx addon."""

def apply(replace, p):
    options = [
        ('DefaultEnglish', 'Start in English mode', 'false'),
        ('DefaultFullSpace', 'Start with fullwidth characters', 'false'),
        ('EscCleanAllBuf', 'Escape clears the entire composition', 'false'),
        ('EnableAutoLearn', 'Automatically learn phrases', 'true'),
        ('EnableFullwidthToggleKey', 'Shift Space toggles fullwidth characters', 'false'),
        ('FullShapeSymbols', 'Shift punctuation uses fullwidth symbols', 'true'),
        ('EnableCapsLock', 'Use Caps Lock to select Chinese or English', 'false'),
        ('LockChineseOnCapsLock', 'Caps Lock on selects Chinese', 'true'),
        ('ShowNotification', 'Show Chinese English mode notification', 'true'),
        ('CursorCandidateList', 'Use arrow keys to select candidates', 'true'),
        ('SortCandidatesByFrequency', 'Sort candidates by frequency (libchewing 0.9+)', 'false'),
    ]
    config = ''.join('    Option<bool> '+key+'{this, "'+key+'", _("'+label+'"), '+default+'};\n' for key,label,default in options)
    config += '''    Option<int, IntConstrain> ShiftKeySensitivity{this, "ShiftKeySensitivity",
        _("Maximum Shift tap duration (ms)"), 200, IntConstrain(100, 1000)};
    Option<int, IntConstrain> ConversionEngine{this, "ConversionEngine",
        _("Conversion engine: 0 simple, 1 smart, 2 fuzzy (libchewing 0.9+)"), 1, IntConstrain(0, 2)};
'''
    replace('src/eim.h','    Option<bool> EnableShiftLetterEnglish{',config+'    Option<bool> EnableShiftLetterEnglish{')
    replace('src/eim.h','    void observeDoubleShift(KeyEvent &event);',
            '    void setInternalMode(InputContext *ic, int mode);\n    void observeDoubleShift(KeyEvent &event);')
    replace('src/eim.cpp','#include "eim.h"','#include "eim.h"\n#include <dlfcn.h>')
    replace('src/eim.cpp', '''    chewing_set_KBType(
        ctx, chewing_KBStr2Num(
                 builtin_keymaps[static_cast<int>(*config_.Layout)].data()));''',
'''    const int requestedLayout = chewing_KBStr2Num(
        builtin_keymaps[static_cast<int>(*config_.Layout)].data());
    // Modern libchewing resets the active reading even for the same layout.
    if (chewing_get_KBType(ctx) != requestedLayout)
        chewing_set_KBType(ctx, requestedLayout);''')
    replace('src/eim.h', '    ChewingConfig config_;',
'''    ChewingConfig config_;
    bool typingDefaultsInitialized_ = false;
    bool previousDefaultEnglish_ = false;
    bool previousDefaultFullSpace_ = false;''')
    replace('src/eim.cpp','    chewing_set_ChiEngMode(ctx, CHINESE_MODE);',
'''    // Saving unrelated settings must not undo a manual or per-application mode.
    // Defaults initialize the engine. A changed default applies immediately only
    // when there is no unfinished text or owned F gesture; otherwise it is saved
    // for the next engine start, never replayed after the current text is finished.
    const char *reading = chewing_bopomofo_String_static(ctx);
    const bool idle = !chewing_buffer_Check(ctx) && (!reading || !*reading) &&
        asciiComp_.empty() && !fPreviewActive_ && !fHold_.ownsKeyUp() &&
        fHold_.phase() == chewing_kanata::FHoldPhase::Idle;
    if (!typingDefaultsInitialized_ || idle) {
        if (!typingDefaultsInitialized_ || previousDefaultEnglish_ != *config_.DefaultEnglish)
            chewing_set_ChiEngMode(ctx, *config_.DefaultEnglish ? SYMBOL_MODE : CHINESE_MODE);
        if (!typingDefaultsInitialized_ || previousDefaultFullSpace_ != *config_.DefaultFullSpace)
            chewing_set_ShapeMode(ctx, *config_.DefaultFullSpace ? FULLSHAPE_MODE : HALFSHAPE_MODE);
    }
    typingDefaultsInitialized_ = true;
    previousDefaultEnglish_ = *config_.DefaultEnglish;
    previousDefaultFullSpace_ = *config_.DefaultFullSpace;
    chewing_set_autoLearn(ctx, *config_.EnableAutoLearn ? AUTOLEARN_ENABLED : AUTOLEARN_DISABLED);
    // New C options are dynamically resolved: Noble 0.6 lacks these entry points.
    using HasOption = int (*)(const ChewingContext *, const char *);
    using SetInt = int (*)(ChewingContext *, const char *, int);
    static auto has = reinterpret_cast<HasOption>(dlsym(RTLD_DEFAULT, "chewing_config_has_option"));
    static auto set = reinterpret_cast<SetInt>(dlsym(RTLD_DEFAULT, "chewing_config_set_int"));
    if (has && set) {
        if (has(ctx, "chewing.sort_candidates_by_frequency") == 1)
            set(ctx, "chewing.sort_candidates_by_frequency", *config_.SortCandidatesByFrequency ? 1 : 0);
        if (has(ctx, "chewing.conversion_engine") == 1)
            set(ctx, "chewing.conversion_engine", *config_.ConversionEngine);
    } else {
        config_.SortCandidatesByFrequency.setValue(false);
        config_.ConversionEngine.setValue(1);
    }''')
    replace('src/eim.cpp','    chewing_set_escCleanAllBuf(ctx, 1);',
            '    chewing_set_escCleanAllBuf(ctx, *config_.EscCleanAllBuf ? 1 : 0);')
    # Reset/focus lifecycle always discards the old context, independently of Esc preference.
    replace('src/eim.cpp','    chewing_handle_Esc(ctx);\n    updateUI(event.inputContext());',
'''    const int escapePreference = chewing_get_escCleanAllBuf(ctx);
    chewing_set_escCleanAllBuf(ctx, 1);
    chewing_handle_Esc(ctx);
    chewing_cand_close(ctx);
    chewing_clean_preedit_buf(ctx);
    chewing_clean_bopomofo_buf(ctx);
    chewing_set_escCleanAllBuf(ctx, escapePreference);
    updateUI(event.inputContext());''')
    replace('src/eim.cpp','void ChewingEngine::observeDoubleShift(KeyEvent &event) {',
'''void ChewingEngine::setInternalMode(InputContext *ic, int mode) {
    if (chewing_get_ChiEngMode(context_.get()) == mode) return;
    { std::lock_guard<std::mutex> lock(ollamaMutex_);
      ++ollamaGeneration_; ollamaSuggestion_.clear(); }
    chewing_set_ChiEngMode(context_.get(), mode);
    updateUI(ic);
    if (*config_.ShowNotification) instance_->showInputMethodInformation(ic);
}

void ChewingEngine::observeDoubleShift(KeyEvent &event) {''')
    replace('src/eim.cpp','    if (!*config_.EnableDoubleShift || !ic->hasFocus() ||',
            '    if (!ic->hasFocus() ||')
    replace('src/eim.cpp','    if (doubleShiftIc_.get() != ic) {',
'''    if (*config_.EnableCapsLock) {
        resetDoubleShift();
        const auto sym = event.origKey().sym();
        const bool modified = event.origKey().states().testAny(
            KeyStates{KeyState::Ctrl, KeyState::Alt, KeyState::Super, KeyState::Meta, KeyState::Hyper});
        if (!modified) {
            bool locked = event.origKey().states().test(KeyState::CapsLock);
            if (sym == FcitxKey_Caps_Lock && !event.isRelease() &&
                !event.rawKey().states().test(KeyState::Repeat)) locked = !locked;
            if (canToggleInternalMode(ic))
                setInternalMode(ic, locked == *config_.LockChineseOnCapsLock ? CHINESE_MODE : SYMBOL_MODE);
            // Forward modifier events to the client; prevent Fcitx single-Shift deactivation.
            if (sym == FcitxKey_Shift_L || sym == FcitxKey_Shift_R || sym == FcitxKey_Caps_Lock)
                event.filter();
        }
        return;
    }
    if (!*config_.EnableDoubleShift) { resetDoubleShift(); return; }
    if (doubleShiftIc_.get() != ic) {''')
    replace('src/eim.cpp','        static_cast<uint32_t>(*config_.DoubleShiftIntervalMs));',
'''        static_cast<uint32_t>(*config_.DoubleShiftIntervalMs),
        static_cast<uint32_t>(*config_.ShiftKeySensitivity));''')
    replace('src/eim.cpp','''        { std::lock_guard<std::mutex> lock(ollamaMutex_);
          ++ollamaGeneration_; ollamaSuggestion_.clear(); }
        chewing_set_ChiEngMode(context_.get(),
            chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ?
                SYMBOL_MODE : CHINESE_MODE);
        appRules_.manualOverride(appRuleGeneration_, activeProgram_,
            chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ?
                chewing_kanata::AppRuleMode::Bopomofo : chewing_kanata::AppRuleMode::English);
        updateUI(ic);
        instance_->showInputMethodInformation(ic);''',
'''        setInternalMode(ic, chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ?
                SYMBOL_MODE : CHINESE_MODE);
        appRules_.manualOverride(appRuleGeneration_, activeProgram_,
            chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ?
                chewing_kanata::AppRuleMode::Bopomofo : chewing_kanata::AppRuleMode::English);''')
    replace('src/eim.cpp','''    } else if (keyEvent.key().check(FcitxKey_space, KeyState::Shift)) {
        chewing_handle_ShiftSpace(ctx);''',
'''    } else if (keyEvent.key().check(FcitxKey_space, KeyState::Shift)) {
        if (!*config_.EnableFullwidthToggleKey) return;
        // Direct shape update works with both 0.6 and 0.11 and never invokes Shift language switching.
        chewing_set_ShapeMode(ctx, chewing_get_ShapeMode(ctx) == FULLSHAPE_MODE ? HALFSHAPE_MODE : FULLSHAPE_MODE);
        keyEvent.filterAndAccept();
        return updateUI(ic);''')
    replace('src/eim.cpp','''        chewing_handle_Default(ctx, scan_code);
        chewing_set_easySymbolInput(ctx, 0);''',
'''        const int originalMode = chewing_get_ChiEngMode(ctx);
        const bool halfwidthShift = !*config_.FullShapeSymbols && originalMode == CHINESE_MODE &&
            keyEvent.rawKey().states().test(KeyState::Shift) &&
            !(scan_code >= 'a' && scan_code <= 'z') && !(scan_code >= 'A' && scan_code <= 'Z');
        if (halfwidthShift) chewing_set_ChiEngMode(ctx, SYMBOL_MODE);
        chewing_handle_Default(ctx, scan_code);
        if (halfwidthShift) chewing_set_ChiEngMode(ctx, originalMode);
        chewing_set_easySymbolInput(ctx, 0);''')
    replace('src/eim.cpp','''class ChewingCandidateList : public CandidateList,
                             public PageableCandidateList {''',
'''class ChewingCandidateList : public CandidateList,
                             public PageableCandidateList,
                             public CursorMovableCandidateList {''')
    replace('src/eim.cpp','        setPageable(this);',
'''        setPageable(this);
        if (*engine_->config().CursorCandidateList) setCursorMovable(this);''')
    replace('src/eim.cpp','    int cursorIndex() const override { return -1; }',
'''    int cursorIndex() const override { return *engine_->config().CursorCandidateList ? cursor_ : -1; }
    void prevCandidate() override { if (size()) cursor_ = (cursor_ + size() - 1) % size(); }
    void nextCandidate() override { if (size()) cursor_ = (cursor_ + 1) % size(); }''')
    replace('src/eim.cpp','    bool hasPrev_ = false;','    int cursor_ = 0;\n    bool hasPrev_ = false;')
    replace('src/eim.cpp','''    const KeyList keypadKeys{Key{FcitxKey_KP_1}, Key{FcitxKey_KP_2},''',
'''    if (*config_.CursorCandidateList) {
        const auto &list = ic->inputPanel().candidateList();
        if (list && list->toCursorMovable()) {
            const bool previous = keyEvent.key().check(FcitxKey_Left) || keyEvent.key().check(FcitxKey_Up);
            const bool next = keyEvent.key().check(FcitxKey_Right) || keyEvent.key().check(FcitxKey_Down);
            if (previous || next) {
                if (previous) list->toCursorMovable()->prevCandidate();
                else list->toCursorMovable()->nextCandidate();
                ic->updateUserInterface(UserInterfaceComponent::InputPanel);
                return keyEvent.filterAndAccept();
            }
            if (keyEvent.key().check(FcitxKey_Return) && list->cursorIndex() >= 0) {
                list->candidate(list->cursorIndex()).select(ic);
                return keyEvent.filterAndAccept();
            }
        }
    }
    const KeyList keypadKeys{Key{FcitxKey_KP_1}, Key{FcitxKey_KP_2},''')
    replace('src/eim.cpp', '"KB_GIN_YEIH"', '"KB_GIN_YIEH"')
    replace('src/eim.cpp', '    } else if (keyEvent.key().check(FcitxKey_Escape)) {\n        chewing_handle_Esc(ctx);',
        '    } else if (keyEvent.key().check(FcitxKey_Escape)) {\n        chewing_handle_Esc(ctx);\n        if (chewing_buffer_Check(ctx)) {\n            keyEvent.filterAndAccept();\n            return updateUI(ic);\n        }')
    # Preserve existing serialized names; append newer layouts rather than reindexing old ones.
    extra_layouts = [('ThlPinyin','THL Pinyin Keyboard','KB_THL_PINYIN'),
        ('Mps2Pinyin','MPS2 Pinyin Keyboard','KB_MPS2_PINYIN'),
        ('Colemak','Colemak Keyboard','KB_COLEMAK'),
        ('ColemakDhAnsi','Colemak DH ANSI Keyboard','KB_COLEMAK_DH_ANSI'),
        ('ColemakDhOrth','Colemak DH Orth Keyboard','KB_COLEMAK_DH_ORTH'),
        ('Workman','Workman Keyboard','KB_WORKMAN')]
    replace('src/eim.h','    Carpalx\n};','    Carpalx,\n'+',\n'.join('    '+v[0] for v in extra_layouts)+'\n};')
    replace('src/eim.h','                       "Carpalx Keyboard");',
        '                       "Carpalx Keyboard", '+', '.join('"'+v[1]+'"' for v in extra_layouts)+');')
    replace('src/eim.h','                                  N_("Carpalx Keyboard"));',
        '                                  N_("Carpalx Keyboard"), '+', '.join('N_("'+v[1]+'")' for v in extra_layouts)+');')
    replace('src/eim.cpp','"KB_DACHEN_CP26", "KB_HANYU_PINYIN", "KB_CARPALX"};',
        '"KB_DACHEN_CP26", "KB_HANYU_PINYIN", "KB_CARPALX", '+', '.join('"'+v[2]+'"' for v in extra_layouts)+'};')
    replace('src/eim.h','FCITX_CONFIGURATION(\n    ChewingConfig,',
'''struct SupportedChewingLayout {
    using Type = ChewingLayout;
    bool check(ChewingLayout value) const {
        const char *name = nullptr;
        switch (value) {
'''+''.join('        case ChewingLayout::'+v[0]+': name="'+v[2]+'"; break;\n' for v in extra_layouts)+'''
        default: return true;
        }
        // Both old and modern libchewing may map an unknown name to Default.
        return chewing_KBStr2Num(name) > 0;
    }
    void dumpDescription(RawConfig &) const {}
};

FCITX_CONFIGURATION(
    ChewingConfig,''')
    replace('src/eim.h','OptionWithAnnotation<ChewingLayout, ChewingLayoutI18NAnnotation> Layout{',
        'Option<ChewingLayout, SupportedChewingLayout, DefaultMarshaller<ChewingLayout>, ChewingLayoutI18NAnnotation> Layout{')
    # Clearly name the normal Taiwanese keyboard without changing serialized values.
    replace('po/zh_TW.po','msgid "Default Keyboard"\nmsgstr "預設鍵盤"',
        'msgid "Default Keyboard"\nmsgstr "標準注音（大千）"')
    translations = {
        'Start in English mode':'預設以英文模式啟動（保留 F 分層）',
        'Start with fullwidth characters':'預設以全形模式啟動',
        'Escape clears the entire composition':'使用 Esc 清空編輯區字串',
        'Automatically learn phrases':'自動學習常用詞與新詞',
        'Shift Space toggles fullwidth characters':'使用 Shift＋Space 切換全半形',
        'Shift punctuation uses fullwidth symbols':'使用 Shift 輸入全形標點符號',
        'Use Caps Lock to select Chinese or English':'使用 Caps Lock 切換中英文',
        'Caps Lock on selects Chinese':'Caps Lock 亮燈鎖定中文',
        'Show Chinese English mode notification':'顯示中英切換通知',
        'Use arrow keys to select candidates':'使用方向鍵移動候選游標',
        'Sort candidates by frequency (libchewing 0.9+)':'依常用程度排序候選（需 libchewing 0.9 以上）',
        'Maximum Shift tap duration (ms)':'Shift 長按敏感度（毫秒）',
        'Conversion engine: 0 simple, 1 smart, 2 fuzzy (libchewing 0.9+)':'選詞模式：0 簡單、1 智慧、2 模糊（需 libchewing 0.9 以上）',
        'THL Pinyin Keyboard':'台灣華語羅馬拼音',
        'MPS2 Pinyin Keyboard':'注音二式',
        'Colemak Keyboard':'Colemak 鍵盤',
        'Colemak DH ANSI Keyboard':'Colemak-DH ANSI 鍵盤',
        'Colemak DH Orth Keyboard':'Colemak-DH Orth 鍵盤',
        'Workman Keyboard':'Workman 鍵盤',
    }
    import json
    with (p/'po/zh_TW.po').open('a') as out:
        for english, chinese in translations.items():
            out.write('\nmsgid '+json.dumps(english)+'\nmsgstr '+json.dumps(chinese,ensure_ascii=False)+'\n')
