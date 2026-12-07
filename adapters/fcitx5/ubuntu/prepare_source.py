#!/usr/bin/env python3
"""Prepare a pinned, disposable upstream checkout; never patch a user checkout."""
from pathlib import Path
import shutil
import subprocess
import sys
sys.dont_write_bytecode = True

p = Path(sys.argv[1]).resolve()
expected = '918156ad0157da66a8fd1afff5fbcad40e38a85b'
if subprocess.check_output(['git', '-C', str(p), 'rev-parse', 'HEAD'], text=True).strip() != expected:
    raise SystemExit('Unexpected upstream revision')
if subprocess.check_output(['git', '-C', str(p), 'status', '--porcelain'], text=True).strip():
    raise SystemExit('Source checkout must be clean')

adapter_root = Path(__file__).resolve().parents[1]
for hdr in ('fcitx5_json.h', 'fcitx5_f_hold.h', 'fcitx5_app_rules.h',
            'fcitx5_engineering_lexicon.h', 'fcitx5_sha256.h', 'fcitx5_ollama.h',
            'fcitx5_user_dict_policy.h'):
    shutil.copy2(adapter_root / 'include' / hdr, p / 'src' / hdr)
for src_file in ('fcitx5_json.cpp', 'fcitx5_f_hold.cpp', 'fcitx5_app_rules.cpp',
                 'fcitx5_engineering_lexicon.cpp', 'fcitx5_ollama.cpp',
                 'fcitx5_user_dict_policy.cpp'):
    shutil.copy2(adapter_root / 'src' / src_file, p / 'src' / src_file)

def replace(path, old, new):
    f = p / path
    s = f.read_text()
    if old not in s:
        raise SystemExit(f'Upstream context changed: {path} (missing: {old[:60]!r})')
    f.write_text(s.replace(old, new, 1))

# --- Patch src/eim.h ---
replace(
    'src/eim.h',
    '#include <type_traits>',
    '#include <atomic>\n#include <chrono>\n#include <memory>\n#include <mutex>\n#include <string>\n#include <type_traits>\n#include <unordered_map>\n#include <fcitx-utils/event.h>\n'
    '#include <fcitx-utils/eventdispatcher.h>\n#include "fcitx5_f_hold.h"\n#include "fcitx5_app_rules.h"\n'
    '#include "fcitx5_engineering_lexicon.h"\n#include "fcitx5_ollama.h"',
)
replace(
    'src/eim.h',
    '    OptionWithAnnotation<ChewingLayout, ChewingLayoutI18NAnnotation> Layout{\n'
    '        this, "Layout", _("Keyboard Layout"), ChewingLayout::Default};);',
    '    OptionWithAnnotation<ChewingLayout, ChewingLayoutI18NAnnotation> Layout{\n'
    '        this, "Layout", _("Keyboard Layout"), ChewingLayout::Default};\n'
    '    Option<int, IntConstrain> FHoldDelayMs{\n'
    '        this, "FHoldDelayMs", _("F Hold Delay (ms)"), 150,\n'
    '        IntConstrain(100, 1000)};\n'
    '    Option<bool> EnableShiftLetterEnglish{\n'
    '        this, "EnableShiftLetterEnglish",\n'
    '        _("Shift+Letter English & Engineering Terms"), true};\n'
    '    Option<bool> EnableEngineeringLexicon{\n'
    '        this, "EnableEngineeringLexicon",\n'
    '        _("Enable Engineering Lexicon"), true};\n'
    '    Option<bool> EnableAppInputRules{\n'
    '        this, "EnableAppInputRules",\n'
    '        _("Enable Per-App Input Mode Rules"), true};\n'
    '    Option<bool> EnableOllama{\n'
    '        this, "EnableOllama", _("Enable Local Ollama Prediction"), false};\n'
    '    Option<std::string> OllamaModel{\n'
    '        this, "OllamaModel", _("Local Ollama GGUF Model"), ""};\n'
    '    Option<int, IntConstrain> OllamaPort{\n'
    '        this, "OllamaPort", _("Local Ollama Loopback Port"), 11434,\n'
    '        IntConstrain(1024, 65535)};);',
)
replace('src/eim.h', 'conf/chewing.conf', 'conf/ai-chewing.conf')
replace(
    'src/eim.h',
    '    UniqueCPtr<ChewingContext, chewing_delete> context_;',
    '    std::string computeNativeFPreview() const;\n'
    '    void startFHoldTimer(InputContext *ic, uint64_t delayMs);\n'
    '    void invalidateFHoldTimer();\n'
    '    void cancelFHold(InputContext *ic, bool updateUi = true);\n'
    '    void replayFTap(InputContext *ic);\n'
    '    void commitFLayerSymbols(InputContext *ic);\n'
    '    bool handleShiftLetterEnglish(KeyEvent &keyEvent);\n'
    '    void triggerOllamaPrediction(InputContext *ic);\n'
    '    void loadFeatureConfigs();\n'
    '    void loadAppInputRules();\n'
    '    void processNormalKeyEvent(const InputMethodEntry &entry, KeyEvent &keyEvent);\n'
    '\n'
    '    UniqueCPtr<ChewingContext, chewing_delete> context_;\n'
    '    UniqueCPtr<ChewingContext, chewing_delete> previewContext_;\n'
    '    chewing_kanata::FHoldGesture fHold_;\n'
    '    chewing_kanata::FCompositionBuffer fBuffer_;\n'
    '    std::unordered_map<uint16_t, std::string> fLayerOverrides_;\n'
    '    chewing_kanata::FLayerMappingSnapshot fSnapshot_;\n'
    '    std::unique_ptr<EventSourceTime> fHoldTimer_;\n'
    '    InputContext *fHoldIc_ = nullptr;\n'
    '    uint64_t fHoldGeneration_ = 0;\n'
    '    bool fPreviewActive_ = false;\n'
    '    bool fReusesReading_ = false;\n'
    '    std::string fPreviewText_;\n'
    '    std::chrono::steady_clock::time_point fPressSteady_{};\n'
    '    bool fHasPressEventTime_ = false;\n'
    '    uint32_t fPressEventTimeMs_ = 0;\n'
    '    chewing_kanata::AppInputRulesEngine appRules_;\n'
    '    uint64_t appRuleGeneration_ = 0;\n'
    '    std::string activeProgram_;\n'
    '    chewing_kanata::EngineeringLexicon lexicon_;\n'
    '    chewing_kanata::ASCIIComposition asciiComp_;\n'
    '    std::shared_ptr<std::atomic<bool>> alive_ = std::make_shared<std::atomic<bool>>(true);\n'
    '    std::mutex ollamaMutex_;\n'
    '    uint64_t ollamaGeneration_ = 0;\n'
    '    std::string ollamaSuggestion_;\n'
    '    std::shared_ptr<EventDispatcher> ollamaDispatcher_ = std::make_shared<EventDispatcher>();\n'
    '    std::shared_ptr<std::atomic<bool>> ollamaBusy_ = std::make_shared<std::atomic<bool>>(false);',
)

replace('src/eim.h', 'namespace fcitx {',
        'namespace fcitx {\nstd::string aiChewingLocaleDir();')
replace('src/eim.h', 'registerDomain("fcitx5-chewing", FCITX_INSTALL_LOCALEDIR);',
        'registerDomain("fcitx5-chewing", aiChewingLocaleDir().c_str());')

# --- Patch src/eim.cpp ---
replace(
    'src/eim.cpp',
    '#include <cstdarg>',
    '#include <cstdarg>\n#include <cctype>\n#include <cstdlib>\n#include <filesystem>\n#include <fstream>\n#include <dlfcn.h>\n#include <sstream>\n#include <stdexcept>\n#include <thread>\n#include "fcitx5_json.h"\n#include "fcitx5_user_dict_policy.h"',
)

f = p / 'src/eim.cpp'
s = f.read_text()
a = s.index('ChewingContext *getChewingContext() {')
b = s.index('\nChewingEngine::ChewingEngine', a)
s = s[:a] + '''std::filesystem::path getAiChewingDataDir() {
    const char *xdg = std::getenv("XDG_DATA_HOME");
    const char *home = std::getenv("HOME");
    std::filesystem::path root;
    if (xdg && xdg[0] == '/') {
        root = xdg;
    } else if (home && home[0] == '/') {
        root = std::filesystem::path(home) / ".local/share";
    } else {
        throw std::runtime_error("AI Chewing requires an absolute user data directory");
    }
    return root / "ai-chewing";
}

std::filesystem::path getAiChewingConfigDir() {
    const char *xdg = std::getenv("XDG_CONFIG_HOME");
    const char *home = std::getenv("HOME");
    std::filesystem::path root;
    if (xdg && xdg[0] == '/') {
        root = xdg;
    } else if (home && home[0] == '/') {
        root = std::filesystem::path(home) / ".config";
    } else {
        throw std::runtime_error("AI Chewing requires an absolute user config directory");
    }
    return root / "ai-chewing";
}

ChewingContext *getChewingContext() {
    // Explicit database path + backend/format loss-prevention policy.
    const auto directory = getAiChewingDataDir();
    std::filesystem::create_directories(directory);
    const auto database = chewing_kanata::resolveValidatedUserDictPath(
        directory, chewing_kanata::detectUserDictBackend());
    auto *context = chewing_new2(nullptr, database.c_str(), nullptr, nullptr);
    if (!context) {
        throw std::runtime_error("AI Chewing could not open its isolated dictionary");
    }
    return context;
}

std::string aiChewingLocaleDir() {
    Dl_info info{};
    if (dladdr(reinterpret_cast<void *>(&getAiChewingDataDir), &info) && info.dli_fname) {
        return (std::filesystem::path(info.dli_fname).parent_path() / "resources/locale").string();
    }
    return FCITX_INSTALL_LOCALEDIR;
}

ChewingContext *getPreviewChewingContext() {
    auto *context = chewing_new2(nullptr, ":memory:", nullptr, nullptr);
    if (!context) {
        throw std::runtime_error("AI Chewing could not create preview context");
    }
    return context;
}
''' + s[b:]

s = s.replace('conf/chewing.conf', 'conf/ai-chewing.conf')
s = s.replace('    CHEWING_DEBUG() << "KeyEvent: " << keyEvent.key().toString();\n', '')
f.write_text(s)

replace(
    'src/eim.cpp',
    ': instance_(instance), context_(getChewingContext()) {',
    ': instance_(instance), context_(getChewingContext()),\n'
    '      previewContext_(getPreviewChewingContext()) {\n'
    '    ollamaDispatcher_->attach(&instance_->eventLoop());',
)
replace(
    'src/eim.cpp',
    'ChewingEngine::~ChewingEngine() = default;',
    'ChewingEngine::~ChewingEngine() {\n'
    '    alive_->store(false);\n'
    '    invalidateFHoldTimer();\n'
    '    ollamaDispatcher_->detach();\n'
    '}',
)
replace(
    'src/eim.cpp',
    'void ChewingEngine::reloadConfig() {\n'
    '    readAsIni(config_, "conf/ai-chewing.conf");\n'
    '    populateConfig();\n'
    '}',
    'void ChewingEngine::reloadConfig() {\n'
    '    readAsIni(config_, "conf/ai-chewing.conf");\n'
    '    populateConfig();\n'
    '    loadFeatureConfigs();\n'
    '    { std::lock_guard<std::mutex> lk(ollamaMutex_); ++ollamaGeneration_; ollamaSuggestion_.clear(); }\n'
    '}',
)
replace(
    'src/eim.cpp',
    'void ChewingEngine::doReset(InputContextEvent &event) {\n'
    '    ChewingContext *ctx = context_.get();\n'
    '    chewing_handle_Esc(ctx);\n'
    '    updateUI(event.inputContext());\n'
    '}',
    'void ChewingEngine::doReset(InputContextEvent &event) {\n'
    '    cancelFHold(event.inputContext(), false);\n'
    '    asciiComp_.clear();\n'
    '    { std::lock_guard<std::mutex> lk(ollamaMutex_); ++ollamaGeneration_; ollamaSuggestion_.clear(); }\n'
    '    ChewingContext *ctx = context_.get();\n'
    '    chewing_handle_Esc(ctx);\n'
    '    updateUI(event.inputContext());\n'
    '}',
)
replace(
    'src/eim.cpp',
    'void ChewingEngine::activate(const InputMethodEntry &,\n'
    '                             InputContextEvent &event) {\n'
    '    // Request chttrans.\n'
    '    // Fullwidth is not required for chewing.\n'
    '    chttrans();\n'
    '    auto *inputContext = event.inputContext();\n'
    '    if (auto *action =\n'
    '            instance_->userInterfaceManager().lookupAction("chttrans")) {\n'
    '        inputContext->statusArea().addAction(StatusGroup::InputMethod, action);\n'
    '    }\n'
    '}',
    'void ChewingEngine::activate(const InputMethodEntry &,\n'
    '                             InputContextEvent &event) {\n'
    '    // Request chttrans.\n'
    '    // Fullwidth is not required for chewing.\n'
    '    chttrans();\n'
    '    auto *inputContext = event.inputContext();\n'
    '    if (auto *action =\n'
    '            instance_->userInterfaceManager().lookupAction("chttrans")) {\n'
    '        inputContext->statusArea().addAction(StatusGroup::InputMethod, action);\n'
    '    }\n'
    '    loadAppInputRules();\n'
    '    activeProgram_ = inputContext->program();\n'
    '    appRuleGeneration_ = appRules_.onForegroundAppChanged(activeProgram_);\n'
    '    if (*config_.EnableAppInputRules &&\n'
    '        !inputContext->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive) &&\n'
    '        canToggleInternalMode(inputContext)) {\n'
    '        if (auto target = appRules_.target(appRuleGeneration_, activeProgram_, true, true, false)) {\n'
    '            chewing_set_ChiEngMode(\n'
    '                context_.get(),\n'
    '                *target == chewing_kanata::AppRuleMode::English ? SYMBOL_MODE : CHINESE_MODE);\n'
    '        }\n'
    '    }\n'
    '}',
)
replace(
    'src/eim.cpp',
    'void ChewingEngine::deactivate(const InputMethodEntry &entry,\n'
    '                               InputContextEvent &event) {\n'
    '    if (event.type() == EventType::InputContextFocusOut ||\n'
    '        event.type() == EventType::InputContextSwitchInputMethod) {\n'
    '        flushBuffer(event);\n'
    '    } else {\n'
    '        reset(entry, event);\n'
    '    }\n'
    '}',
    'void ChewingEngine::deactivate(const InputMethodEntry &entry,\n'
    '                               InputContextEvent &event) {\n'
    '    cancelFHold(event.inputContext(), false);\n'
    '    asciiComp_.clear();\n'
    '    { std::lock_guard<std::mutex> lk(ollamaMutex_); ++ollamaGeneration_; ollamaSuggestion_.clear(); }\n'
    '    if (event.type() == EventType::InputContextFocusOut ||\n'
    '        event.type() == EventType::InputContextSwitchInputMethod) {\n'
    '        flushBuffer(event);\n'
    '    } else {\n'
    '        reset(entry, event);\n'
    '    }\n'
    '}',
)

# Replace keyEvent with F-hold + ShiftLetter + Ollama + processNormalKeyEvent
old_key_event_start = 'void ChewingEngine::keyEvent(const InputMethodEntry &entry,\n                             KeyEvent &keyEvent) {'
new_key_event_prefix = '''void ChewingEngine::loadAppInputRules() {
    // A user document, including an empty rules array, takes full precedence.
    // Invalid/unreadable user documents disable rules instead of falling back.
    auto path = getAiChewingConfigDir() / "app-rules.json";
    std::error_code error;
    const bool exists = std::filesystem::exists(path, error);
    if (!exists && !error) {
        Dl_info info{};
        if (dladdr(reinterpret_cast<void *>(&getAiChewingDataDir), &info) && info.dli_fname) {
            path = std::filesystem::path(info.dli_fname).parent_path() /
                "resources" / "app-rules.default.json";
        }
    }
    appRules_.loadFromJsonFile(path.string());
}

void ChewingEngine::loadFeatureConfigs() {
    try {
        const auto cfgDir = getAiChewingConfigDir();
        const auto dataDir = getAiChewingDataDir();
        loadAppInputRules();

        lexicon_.loadManagedFromFile((dataDir / "managed-lexicon" / "active.json").string());
        lexicon_.resetEnglishAndEngineering(*config_.EnableEngineeringLexicon);
        if (*config_.EnableEngineeringLexicon) {
            Dl_info moduleInfo{};
            if (dladdr(reinterpret_cast<void *>(&getAiChewingDataDir), &moduleInfo) && moduleInfo.dli_fname) {
                const auto resources = std::filesystem::path(moduleInfo.dli_fname).parent_path() / "resources";
                lexicon_.loadFromFile((resources / "engineering-terms.json").string(), false);
                lexicon_.loadCommonEnglish((resources / "common-english" / "words.tsv").string());
            }
            lexicon_.loadFromFile((dataDir / "engineering-terms.json").string(), false);
            lexicon_.loadFromFile((dataDir / "engineering-terms.user.json").string(), true);
        } else {
            lexicon_.clearUserTerms();
        }

        fLayerOverrides_.clear();
        std::ifstream fIfs(cfgDir / "f-layer.json");
        if (fIfs) {
            std::ostringstream ss;
            ss << fIfs.rdbuf();
            if (auto root = chewing_kanata::parseJson(ss.str(), 65536);
                root && root->isObject()) {
                for (const auto &[k, v] : *root->asObject()) {
                    if (!v.isString()) continue;
                    try {
                        unsigned long vk = std::stoul(k);
                        if (vk <= 0xFFFF) {
                            fLayerOverrides_[static_cast<uint16_t>(vk)] = *v.asString();
                        }
                    } catch (...) {}
                }
            }
        }
    } catch (...) {
        // Keep safe defaults if XDG paths are unavailable.
    }
}

std::string ChewingEngine::computeNativeFPreview() const {
    if (chewing_get_ChiEngMode(context_.get()) != CHINESE_MODE) {
        return "f";
    }
    auto *pctx = previewContext_.get();
    chewing_handle_Esc(pctx);
    chewing_set_KBType(pctx, chewing_get_KBType(context_.get()));
    chewing_set_ChiEngMode(pctx, CHINESE_MODE);
    chewing_handle_Default(pctx, 'f');
    const char *zuin = chewing_bopomofo_String_static(pctx);
    std::string preview;
    if (zuin && zuin[0] != '\\0') {
        preview = zuin;
    } else {
        UniqueCPtr<char, chewing_free> buf(chewing_buffer_String(pctx));
        if (buf && buf.get()[0] != '\\0') {
            preview = buf.get();
        } else if (chewing_commit_Check(pctx)) {
            UniqueCPtr<char, chewing_free> com(chewing_commit_String(pctx));
            if (com && com.get()[0] != '\\0') {
                preview = com.get();
            }
        }
    }
    chewing_handle_Esc(pctx);
    return preview.empty() ? std::string("f") : preview;
}

void ChewingEngine::invalidateFHoldTimer() {
    ++fHoldGeneration_;
    fHoldTimer_.reset();
    fHoldIc_ = nullptr;
}

void ChewingEngine::startFHoldTimer(InputContext *ic, uint64_t delayMs) {
    invalidateFHoldTimer();
    fHoldIc_ = ic;
    const uint64_t gen = fHoldGeneration_;
    const uint64_t fireAtUsec = now(CLOCK_MONOTONIC) + (delayMs + 1) * 1000ULL;
    fHoldTimer_ = instance_->eventLoop().addTimeEvent(
        CLOCK_MONOTONIC, fireAtUsec, 1000ULL,
        [this, gen](EventSourceTime *, uint64_t) {
            if (gen != fHoldGeneration_ || !fHoldIc_) {
                return true;
            }
            InputContext *targetIc = fHoldIc_;
            auto effects = fHold_.handle(chewing_kanata::FHoldEventType::Timeout);
            for (auto eff : effects) {
                if (eff == chewing_kanata::FHoldEffect::BeginLayer) {
                    fPreviewActive_ = false;
                    fPreviewText_.clear();
                    fBuffer_.clear();
                    updateUI(targetIc);
                }
            }
            return true;
        });
}

void ChewingEngine::cancelFHold(InputContext *ic, bool updateUi) {
    const bool hadState =
        fHold_.phase() != chewing_kanata::FHoldPhase::Idle ||
        fHold_.ownsKeyUp() || fPreviewActive_ || !fBuffer_.symbols().empty();
    invalidateFHoldTimer();
    fHold_.handle(chewing_kanata::FHoldEventType::Cancel);
    fReusesReading_ = false;
    fPreviewActive_ = false;
    fPreviewText_.clear();
    fBuffer_.clear();
    if (updateUi && hadState && ic) {
        updateUI(ic);
    }
}

void ChewingEngine::replayFTap(InputContext *ic) {
    auto *ctx = context_.get();
    chewing_set_easySymbolInput(ctx, 0);
    chewing_handle_Default(ctx, 'f');
    if (chewing_commit_Check(ctx)) {
        UniqueCPtr<char, chewing_free> str(chewing_commit_String(ctx));
        if (ic) {
            ic->commitString(str.get());
        }
    }
}

void ChewingEngine::commitFLayerSymbols(InputContext *ic) {
    const std::string &syms = fBuffer_.symbols();
    if (syms.empty() || !ic) {
        return;
    }
    auto *ctx = context_.get();
    const char *zuin = chewing_bopomofo_String_static(ctx);
    const bool hasActivePreedit =
        chewing_buffer_Len(ctx) > 0 || (zuin && zuin[0] != '\\0');
    bool allPrintableAscii = true;
    for (unsigned char c : syms) {
        if (c < 0x20 || c > 0x7E) {
            allPrintableAscii = false;
            break;
        }
    }
    if (hasActivePreedit && allPrintableAscii && !ic->inputPanel().candidateList()) {
        chewing_set_easySymbolInput(ctx, 0);
        for (unsigned char c : syms) {
            chewing_handle_Default(ctx, static_cast<int>(c));
            if (chewing_commit_Check(ctx)) {
                UniqueCPtr<char, chewing_free> str(chewing_commit_String(ctx));
                ic->commitString(str.get());
            }
        }
        return;
    }
    ic->commitString(syms);
}

bool ChewingEngine::handleShiftLetterEnglish(KeyEvent &keyEvent) {
    auto *ic = keyEvent.inputContext();
    if (!*config_.EnableShiftLetterEnglish ||
        ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive) ||
        ic->inputPanel().candidateList() ||
        chewing_get_ChiEngMode(context_.get()) != CHINESE_MODE) {
        return false;
    }
    const auto sym = keyEvent.key().sym();
    const bool shiftHeld = keyEvent.rawKey().states().test(KeyState::Shift);

    if (asciiComp_.empty()) {
        if (shiftHeld && sym >= FcitxKey_A && sym <= FcitxKey_Z &&
            !keyEvent.rawKey().states().testAny(KeyStates{KeyState::Ctrl, KeyState::Alt, KeyState::Super})) {
            std::string initial(1, static_cast<char>(sym));
            asciiComp_ = chewing_kanata::ASCIIComposition(initial, lexicon_);
            updateUI(ic);
            keyEvent.filterAndAccept();
            return true;
        }
        return false;
    }

    if (keyEvent.key().check(FcitxKey_Escape)) {
        asciiComp_.clear();
        updateUI(ic);
        keyEvent.filterAndAccept();
        return true;
    }
    if (keyEvent.key().check(FcitxKey_Return)) {
        ic->commitString(asciiComp_.display());
        asciiComp_.clear();
        updateUI(ic);
        keyEvent.filterAndAccept();
        return true;
    }
    if (keyEvent.key().check(FcitxKey_space)) {
        ic->commitString(asciiComp_.display() + " ");
        asciiComp_.clear();
        updateUI(ic);
        keyEvent.filterAndAccept();
        return true;
    }
    if (keyEvent.key().check(FcitxKey_Tab) || keyEvent.key().check(FcitxKey_Down)) {
        asciiComp_.cycle(1, lexicon_);
        updateUI(ic);
        keyEvent.filterAndAccept();
        return true;
    }
    if (keyEvent.key().check(FcitxKey_Up)) {
        asciiComp_.cycle(-1, lexicon_);
        updateUI(ic);
        keyEvent.filterAndAccept();
        return true;
    }
    if (keyEvent.key().check(FcitxKey_BackSpace)) {
        asciiComp_.backspace(lexicon_);
        updateUI(ic);
        keyEvent.filterAndAccept();
        return true;
    }
    if (sym >= 0x21 && sym <= 0x7E) {
        std::string ch(1, static_cast<char>(sym));
        if (asciiComp_.insert(ch, lexicon_)) {
            updateUI(ic);
            keyEvent.filterAndAccept();
            return true;
        }
    }
    return false;
}

void ChewingEngine::triggerOllamaPrediction(InputContext *ic) {
    if (!*config_.EnableOllama || config_.OllamaModel->empty() ||
        ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) {
        return;
    }
    std::string prefix;
    bool isChinese = (chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE);
    if (!asciiComp_.empty()) {
        prefix = asciiComp_.display();
        isChinese = false;
    } else {
        UniqueCPtr<char, chewing_free> buf(chewing_buffer_String(context_.get()));
        if (buf) prefix = buf.get();
    }
    if (prefix.empty() || chewing_bopomofo_String_static(context_.get())[0] != 0) return;

    if (ollamaBusy_->exchange(true)) return;
    const std::string model = *config_.OllamaModel;
    const uint16_t port = static_cast<uint16_t>(*config_.OllamaPort);
    uint64_t gen = 0;
    {
        std::lock_guard<std::mutex> lk(ollamaMutex_);
        gen = ++ollamaGeneration_;
        ollamaSuggestion_.clear();
    }
    auto aliveFlag = alive_;
    auto dispatcher = ollamaDispatcher_;
    auto busy = ollamaBusy_;
    auto contextRef = ic->watch();
    std::thread([this, aliveFlag, dispatcher, busy, contextRef, model, port, prefix, isChinese, gen]() {
        struct BusyReset { std::shared_ptr<std::atomic<bool>> flag;
            ~BusyReset() { flag->store(false); } } reset{busy};
        auto tags = chewing_kanata::OllamaLocalClient::loopbackRequest(port, "GET", "/api/tags");
        if (!tags) return;
        auto verified = chewing_kanata::OllamaLocalClient::selectLocalModel(*tags, model);
        if (!verified) return;
        auto req = chewing_kanata::OllamaLocalClient::buildPredictionRequest(*verified, prefix, isChinese);
        if (!req) return;
        auto chat = chewing_kanata::OllamaLocalClient::loopbackRequest(port, "POST", "/api/chat", *req);
        if (!chat) return;
        auto cont = chewing_kanata::OllamaLocalClient::extractPredictionContinuation(
            *chat, *verified, prefix, isChinese);
        if (!cont || !aliveFlag->load()) return;

        dispatcher->schedule([this, aliveFlag, contextRef, gen, continuation = *cont]() {
            // Object and input-context lifetime checks run only on the event-loop thread.
            if (!aliveFlag->load()) return;
            auto *target = contextRef.get();
            if (!target) return;
            std::lock_guard<std::mutex> lk(ollamaMutex_);
            if (gen == ollamaGeneration_) {
                ollamaSuggestion_ = continuation;
                updateUI(target);
            }
        });
    }).detach();
}

void ChewingEngine::keyEvent(const InputMethodEntry &entry,
                             KeyEvent &keyEvent) {
    auto *ic = keyEvent.inputContext();
    if (fHoldIc_ && fHoldIc_ != ic) {
        cancelFHold(fHoldIc_, false);
    }

    const bool isFKey = (keyEvent.key().sym() == FcitxKey_f ||
                         keyEvent.key().sym() == FcitxKey_F ||
                         keyEvent.rawKey().sym() == FcitxKey_f ||
                         keyEvent.rawKey().sym() == FcitxKey_F);

    if (keyEvent.isRelease()) {
        if (isFKey && fHold_.ownsKeyUp()) {
            auto effects = fHold_.handle(chewing_kanata::FHoldEventType::Release);
            invalidateFHoldTimer();
            fPreviewActive_ = false;
            fPreviewText_.clear();
            bool needUi = false;
            for (auto eff : effects) {
                if (eff == chewing_kanata::FHoldEffect::EndLayer) {
                    if (fBuffer_.layerUsed()) {
                        commitFLayerSymbols(ic);
                    }
                    fBuffer_.clear();
                    needUi = true;
                } else if (eff == chewing_kanata::FHoldEffect::ReplayTap) {
                    if (!fReusesReading_) replayFTap(ic);
                    needUi = true;
                } else if (eff == chewing_kanata::FHoldEffect::Consume) {
                    keyEvent.filterAndAccept();
                }
            }
            fReusesReading_ = false;
            if (needUi) {
                updateUI(ic);
            }
        }
        return;
    }

    if (ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) {
        if (fHold_.phase() != chewing_kanata::FHoldPhase::Idle ||
            fHold_.ownsKeyUp() || fPreviewActive_) {
            cancelFHold(ic, true);
        }
        asciiComp_.clear();
        processNormalKeyEvent(entry, keyEvent);
        return;
    }

    // Check Ollama suggestion accept (Tab) or trigger (Ctrl+Alt+Space)
    if (keyEvent.key().check(FcitxKey_space, KeyStates{KeyState::Ctrl, KeyState::Alt})) {
        cancelFHold(ic, false);
        triggerOllamaPrediction(ic);
        keyEvent.filterAndAccept();
        return;
    }
    {
        std::string sugg;
        {
            std::lock_guard<std::mutex> lk(ollamaMutex_);
            sugg = ollamaSuggestion_;
            ollamaSuggestion_.clear();
            ++ollamaGeneration_;
        }
        if (!sugg.empty() && keyEvent.key().check(FcitxKey_Tab)) {
            if (!asciiComp_.empty()) {
                ic->commitString(asciiComp_.display() + sugg);
                asciiComp_.clear();
            } else {
                chewing_handle_Enter(context_.get());
                if (chewing_commit_Check(context_.get())) {
                    UniqueCPtr<char, chewing_free> prefix(chewing_commit_String(context_.get()));
                    ic->commitString(std::string(prefix.get()) + sugg);
                }
            }
            updateUI(ic);
            keyEvent.filterAndAccept();
            return;
        }
    }

    const bool hasDisallowedMod = keyEvent.rawKey().states().testAny(
        KeyStates{KeyState::Ctrl, KeyState::Alt, KeyState::Super});
    if (hasDisallowedMod) {
        if (fHold_.phase() != chewing_kanata::FHoldPhase::Idle ||
            fHold_.ownsKeyUp() || fPreviewActive_) {
            cancelFHold(ic, true);
        }
        processNormalKeyEvent(entry, keyEvent);
        return;
    }

    const bool shiftHeld = keyEvent.rawKey().states().test(KeyState::Shift);
    if (shiftHeld && fPreviewActive_) {
        cancelFHold(ic, false);
    }

    const bool isShiftF = shiftHeld && isFKey && !fBuffer_.layerUsed();
    if (isFKey && !isShiftF) {
        const bool repeating = fHold_.ownsKeyUp() ||
            keyEvent.rawKey().states().test(KeyState::Repeat);
        const bool eligible = !ic->inputPanel().candidateList() && asciiComp_.empty();
        if (!repeating &&
            fHold_.phase() == chewing_kanata::FHoldPhase::Idle &&
            eligible) {
            fHold_ = chewing_kanata::FHoldGesture(
                static_cast<uint64_t>(*config_.FHoldDelayMs));
            auto effects = fHold_.handle(chewing_kanata::FHoldEventType::Press,
                                         true, false);
            bool scheduled = false;
            for (auto eff : effects) {
                if (eff == chewing_kanata::FHoldEffect::Schedule) {
                    scheduled = true;
                }
            }
            if (scheduled) {
                fPressSteady_ = std::chrono::steady_clock::now();
                fHasPressEventTime_ = (keyEvent.time() != 0);
                fPressEventTimeMs_ = static_cast<uint32_t>(keyEvent.time());
                fBuffer_.clear();
                fSnapshot_ = chewing_kanata::FLayerMappingSnapshot::defaults(fLayerOverrides_);
                const char *reading = chewing_bopomofo_String_static(context_.get());
                fReusesReading_ = chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE &&
                    chewing_get_KBType(context_.get()) == chewing_KBStr2Num("KB_DEFAULT") &&
                    reading && std::string(reading) == "ㄑ";
                fPreviewText_ = fReusesReading_ ? std::string() : computeNativeFPreview();
                fPreviewActive_ = true;
                startFHoldTimer(ic, fHold_.delayMs());
                updateUI(ic);
                keyEvent.filterAndAccept();
                return;
            }
        } else if (repeating ||
                   fHold_.phase() != chewing_kanata::FHoldPhase::Idle) {
            fHold_.handle(chewing_kanata::FHoldEventType::Press, true, true);
            keyEvent.filterAndAccept();
            return;
        }
    }

    if (fHold_.phase() == chewing_kanata::FHoldPhase::Pending ||
        fHold_.phase() == chewing_kanata::FHoldPhase::Held) {
        const auto elapsedMs = static_cast<uint64_t>(
            std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now() - fPressSteady_)
                .count());
        const bool preDeadline = chewing_kanata::ordinaryKeyBeforeDeadline(
            fHold_.phase() == chewing_kanata::FHoldPhase::Held,
            elapsedMs,
            fHold_.delayMs(),
            fHasPressEventTime_,
            fPressEventTimeMs_,
            keyEvent.time() != 0,
            static_cast<uint32_t>(keyEvent.time()),
            fHold_.layerUsed());

        const uint16_t chordVk = chewing_kanata::FLayerMappingSnapshot::keySymToQwertyVk(
            static_cast<uint32_t>(keyEvent.key().sym()));
        const bool earlyChord = chewing_kanata::canStartPhoneticSafeChord(
            chordVk, chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE,
            chewing_get_KBType(context_.get()) == chewing_KBStr2Num("KB_DEFAULT"),
            !asciiComp_.empty(), fHold_.ownsKeyUp(), fSnapshot_.resolve(chordVk).has_value(),
            keyEvent.rawKey().states().test(KeyState::Repeat),
            keyEvent.rawKey().states().testAny(KeyStates{KeyState::Shift, KeyState::Ctrl,
                KeyState::Alt, KeyState::Super, KeyState::CapsLock}));
        if (earlyChord && fHold_.phase() == chewing_kanata::FHoldPhase::Pending) {
            fHold_.handle(chewing_kanata::FHoldEventType::Timeout);
            invalidateFHoldTimer();
            fHoldIc_ = ic;
            fPreviewActive_ = false;
            fPreviewText_.clear();
        }

        if (!earlyChord && (fHold_.phase() == chewing_kanata::FHoldPhase::Pending ||
            preDeadline)) {
            if (fHold_.phase() == chewing_kanata::FHoldPhase::Held) {
                fHold_.handle(chewing_kanata::FHoldEventType::ObservedRelease);
            } else {
                fHold_.handle(chewing_kanata::FHoldEventType::OtherKey);
            }
            invalidateFHoldTimer();
            fPreviewActive_ = false;
            fPreviewText_.clear();
            fBuffer_.clear();
            if (!fReusesReading_) replayFTap(ic);
            fReusesReading_ = false;
            processNormalKeyEvent(entry, keyEvent);
            if (!keyEvent.filtered()) {
                updateUI(ic);
            }
            return;
        }

        // Active Held F-layer
        if (keyEvent.key().check(FcitxKey_BackSpace)) {
            fBuffer_.backspace();
            updateUI(ic);
            keyEvent.filterAndAccept();
            return;
        }
        if (keyEvent.key().check(FcitxKey_Return) && fBuffer_.layerUsed()) {
            commitFLayerSymbols(ic);
            fBuffer_.clear();
            updateUI(ic);
            keyEvent.filterAndAccept();
            return;
        }
        const uint16_t vk = chewing_kanata::FLayerMappingSnapshot::keySymToQwertyVk(
            static_cast<uint32_t>(keyEvent.key().sym()));
        if (auto mapped = fSnapshot_.resolve(vk)) {
            fBuffer_.append(*mapped);
            if (fBuffer_.layerUsed()) {
                if (fReusesReading_) {
                    // Remove only the borrowed, still-isolated reading after accepted output.
                    // Backspace preserves completed Chinese text and its cursor.
                    const char *reading = chewing_bopomofo_String_static(context_.get());
                    if (reading && std::string(reading) == "ㄑ") {
                        chewing_handle_Backspace(context_.get());
                    }
                    fReusesReading_ = false;
                }
                fHold_.handle(chewing_kanata::FHoldEventType::LayerCommand);
            }
            updateUI(ic);
            keyEvent.filterAndAccept();
            return;
        }
        keyEvent.filterAndAccept();
        return;
    }

    if (handleShiftLetterEnglish(keyEvent)) {
        return;
    }

    processNormalKeyEvent(entry, keyEvent);
}

void ChewingEngine::processNormalKeyEvent(const InputMethodEntry &entry,
                                          KeyEvent &keyEvent) {'''

replace('src/eim.cpp', old_key_event_start, new_key_event_prefix)

# Update updateUI to render fOverlay, asciiComp_, and ollamaSuggestion_
replace(
    'src/eim.cpp',
    '    /* there is nothing */\n'
    '    if (zuin.empty() && text.empty() && !ic->inputPanel().candidateList()) {',
    '    std::string fOverlay;\n'
    '    if (fPreviewActive_) {\n'
    '        fOverlay = fPreviewText_;\n'
    '    } else if (fHold_.phase() == chewing_kanata::FHoldPhase::Held) {\n'
    '        fOverlay = fBuffer_.symbols();\n'
    '    }\n'
    '    const std::string asciiOverlay = asciiComp_.empty() ? std::string() : asciiComp_.display();\n'
    '    /* there is nothing */\n'
    '    if (zuin.empty() && text.empty() && !ic->inputPanel().candidateList() &&\n'
    '        fOverlay.empty() && asciiOverlay.empty() && ollamaSuggestion_.empty()) {',
)
replace(
    'src/eim.cpp',
    '    preedit.append(std::string(zuin), {TextFormatFlag::HighLight, format});\n'
    '    preedit.append(text.substr(rcur), format);',
    '    preedit.append(std::string(zuin), {TextFormatFlag::HighLight, format});\n'
    '    if (!fOverlay.empty()) {\n'
    '        preedit.append(fOverlay, {TextFormatFlag::HighLight, format});\n'
    '    }\n'
    '    if (!asciiOverlay.empty()) {\n'
    '        preedit.append(asciiOverlay, {TextFormatFlag::HighLight, format});\n'
    '    }\n'
    '    preedit.append(text.substr(rcur), format);',
)
replace(
    'src/eim.cpp',
    '    if (chewing_aux_Check(ctx)) {\n'
    '        const char *aux_str = chewing_aux_String_static(ctx);\n'
    '        std::string aux = aux_str;\n'
    '        ic->inputPanel().setAuxDown(Text(aux));\n'
    '    }',
    '    if (chewing_aux_Check(ctx)) {\n'
    '        const char *aux_str = chewing_aux_String_static(ctx);\n'
    '        std::string aux = aux_str;\n'
    '        ic->inputPanel().setAuxDown(Text(aux));\n'
    '    } else if (!ollamaSuggestion_.empty()) {\n'
    '        ic->inputPanel().setAuxDown(Text("AI (Tab): " + ollamaSuggestion_));\n'
    '    } else if (!asciiOverlay.empty() && asciiComp_.candidates().size() > 1) {\n'
    '        std::string aux = "Tab: ";\n'
    '        for (size_t i = 0; i < asciiComp_.candidates().size() && i < 5; ++i) {\n'
    '            if (i > 0) aux += " | ";\n'
    '            if (i == asciiComp_.selectedIndex()) aux += "[" + asciiComp_.candidates()[i] + "]";\n'
    '            else aux += asciiComp_.candidates()[i];\n'
    '        }\n'
    '        if (auto ann = lexicon_.annotationFor(asciiOverlay)) {\n'
    '            aux += " — " + *ann;\n'
    '        }\n'
    '        ic->inputPanel().setAuxDown(Text(aux));\n'
    '    }',
)

# Translation domain remains upstream to preserve translated native settings.
(p / 'src/ai-chewing.conf').write_text(
    '[InputMethod]\nName=AI Chewing (Ubuntu)\nName[zh_TW]=AI新酷音（Ubuntu）\n'
    'Icon=fcitx-chewing\nLabel=酷\nLangCode=zh_TW\nAddon=ai-chewing\nConfigurable=True\n'
)
(p / 'src/CMakeLists.txt').write_text('''add_library(ai-chewing MODULE
    eim.cpp
    fcitx5_json.cpp
    fcitx5_f_hold.cpp
    fcitx5_app_rules.cpp
    fcitx5_engineering_lexicon.cpp
    fcitx5_ollama.cpp
    fcitx5_user_dict_policy.cpp)
target_link_libraries(ai-chewing Fcitx5::Core Fcitx5::Config ${CHEWING_TARGET} ${CMAKE_DL_LIBS})
target_compile_features(ai-chewing PRIVATE cxx_std_17)
target_compile_definitions(ai-chewing PRIVATE FCITX_GETTEXT_DOMAIN="fcitx5-chewing")
fcitx5_add_i18n_definition(TARGETS ai-chewing)
install(TARGETS ai-chewing DESTINATION lib/fcitx5)
install(FILES ai-chewing.conf DESTINATION share/fcitx5/inputmethod)
''')
f = p / 'CMakeLists.txt'
s = f.read_text()
a = s.index('fcitx5_translate_desktop_file(org.')
b = s.index('feature_summary', a)
s = s[:a] + s[b:]
f.write_text(s)

# Double Shift is scoped to this engine and precedes Fcitx modifier-only hotkeys.
shutil.copy2(adapter_root / 'include' / 'fcitx5_double_shift.h',
             p / 'src' / 'fcitx5_double_shift.h')
replace('src/eim.h', '#include <atomic>',
        '#include <vector>\n#include <fcitx/inputcontext.h>\n'
        '#include "fcitx5_double_shift.h"\n#include <atomic>')
replace('src/eim.h', 'class ChewingEngine final : public InputMethodEngine {',
        'class ChewingEngine final : public InputMethodEngineV2 {')
replace('src/eim.h', '    Option<bool> EnableShiftLetterEnglish{',
        '    Option<bool> EnableDoubleShift{\n'
        '        this, "EnableDoubleShift", _("Double Shift toggles Chinese/English"), true};\n'
        '    Option<int, IntConstrain> DoubleShiftIntervalMs{\n'
        '        this, "DoubleShiftIntervalMs", _("Double Shift interval (ms)"), 300,\n'
        '        IntConstrain(100, 1000)};\n'
        '    Option<bool> EnableShiftLetterEnglish{')
replace('src/eim.h', '    ChewingContext *context() { return context_.get(); }',
        '    ChewingContext *context() { return context_.get(); }\n'
        '    std::string subModeLabelImpl(const InputMethodEntry &, InputContext &) override;')
replace('src/eim.h', '    std::string computeNativeFPreview() const;',
        '    void observeDoubleShift(KeyEvent &event);\n'
        '    void resetDoubleShift();\n'
        '    bool canToggleInternalMode(InputContext *ic) const;\n'
        '    chewing_kanata::DoubleShiftGesture doubleShift_;\n'
        '    TrackableObjectReference<InputContext> doubleShiftIc_;\n'
        '    std::vector<std::unique_ptr<HandlerTableEntry<EventHandler>>> doubleShiftWatchers_;\n'
        '    std::string computeNativeFPreview() const;')
replace('src/eim.cpp', '    ollamaDispatcher_->attach(&instance_->eventLoop());',
        '''    ollamaDispatcher_->attach(&instance_->eventLoop());
    doubleShiftWatchers_.push_back(instance_->watchEvent(
        EventType::InputContextFocusIn, EventWatcherPhase::PreInputMethod,
        [this](Event &event) {
            auto *ic = static_cast<InputContextEvent &>(event).inputContext();
            loadAppInputRules();
            appRules_.onForegroundAppChanged(ic->program());
        }));
    doubleShiftWatchers_.push_back(instance_->watchEvent(
        EventType::InputContextKeyEvent, EventWatcherPhase::PreInputMethod,
        [this](Event &event) { observeDoubleShift(static_cast<KeyEvent &>(event)); }));
    for (auto type : {EventType::InputContextFocusOut, EventType::InputContextReset,
                      EventType::InputContextSwitchInputMethod,
                      EventType::InputContextCapabilityAboutToChange}) {
        doubleShiftWatchers_.push_back(instance_->watchEvent(
            type, EventWatcherPhase::PreInputMethod, [this](Event &event) {
                if (doubleShiftIc_.get() ==
                    static_cast<InputContextEvent &>(event).inputContext()) {
                    resetDoubleShift();
                }
            }));
    }''')
replace('src/eim.cpp', '    alive_->store(false);',
        '    doubleShiftWatchers_.clear();\n    alive_->store(false);')
replace('src/eim.cpp', 'void ChewingEngine::reloadConfig() {',
        'void ChewingEngine::reloadConfig() {\n    resetDoubleShift();')
replace('src/eim.cpp', 'void ChewingEngine::doReset(InputContextEvent &event) {',
        'void ChewingEngine::doReset(InputContextEvent &event) {\n    resetDoubleShift();')
replace('src/eim.cpp', '    activeProgram_ = inputContext->program();',
        '    resetDoubleShift();\n    activeProgram_ = inputContext->program();')
replace('src/eim.cpp',
        'void ChewingEngine::deactivate(const InputMethodEntry &entry,\n'
        '                               InputContextEvent &event) {',
        'void ChewingEngine::deactivate(const InputMethodEntry &entry,\n'
        '                               InputContextEvent &event) {\n'
        '    resetDoubleShift();')

replace('src/eim.cpp', 'void ChewingEngine::keyEvent(const InputMethodEntry &entry,',
r'''void ChewingEngine::resetDoubleShift() {
    doubleShift_.reset();
    doubleShiftIc_ = {};
}

bool ChewingEngine::canToggleInternalMode(InputContext *ic) const {
    const char *reading = chewing_bopomofo_String_static(context_.get());
    // Changing libchewing mode with unfinished text could commit or discard it.
    // Require an empty composition; never invent recovery text.
    return !chewing_buffer_Check(context_.get()) && (!reading || !*reading) &&
        asciiComp_.empty() && !ic->inputPanel().candidateList() &&
        !fPreviewActive_ && !fHold_.ownsKeyUp() &&
        fHold_.phase() == chewing_kanata::FHoldPhase::Idle;
}

std::string ChewingEngine::subModeLabelImpl(const InputMethodEntry &, InputContext &) {
    return chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ? "中" : "EN";
}

void ChewingEngine::observeDoubleShift(KeyEvent &event) {
    auto *ic = event.inputContext();
    if (!*config_.EnableDoubleShift || !ic->hasFocus() ||
        instance_->inputMethodEngine(ic) != this ||
        ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) {
        resetDoubleShift();
        return;
    }
    if (doubleShiftIc_.get() != ic) {
        resetDoubleShift();
        doubleShiftIc_ = ic->watch();
    }
    const auto sym = event.origKey().sym();
    const bool shift = sym == FcitxKey_Shift_L || sym == FcitxKey_Shift_R;
    if (!shift) {
        doubleShift_.otherKey();
        return;
    }
    const bool disallowed = event.origKey().states().testAny(
        KeyStates{KeyState::Ctrl, KeyState::Alt, KeyState::Super,
                  KeyState::Hyper, KeyState::Meta});
    const bool repeat = event.rawKey().states().test(KeyState::Repeat);
    const bool eventClock = event.time() != 0;
    const auto time = eventClock ? static_cast<uint32_t>(event.time()) :
        static_cast<uint32_t>(std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count());
    const bool toggle = doubleShift_.shift(static_cast<uint32_t>(sym),
        event.isRelease(), repeat, disallowed, time, eventClock,
        static_cast<uint32_t>(*config_.DoubleShiftIntervalMs));
    // Prevent Fcitx's default Shift_L AltTriggerKeys from leaving this engine,
    // but continue forwarding Shift modifiers to the client (selection/casing).
    if (!disallowed) event.filter();
    if (toggle && canToggleInternalMode(ic)) {
        { std::lock_guard<std::mutex> lock(ollamaMutex_);
          ++ollamaGeneration_; ollamaSuggestion_.clear(); }
        chewing_set_ChiEngMode(context_.get(),
            chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ?
                SYMBOL_MODE : CHINESE_MODE);
        appRules_.manualOverride(appRuleGeneration_, activeProgram_,
            chewing_get_ChiEngMode(context_.get()) == CHINESE_MODE ?
                chewing_kanata::AppRuleMode::Bopomofo : chewing_kanata::AppRuleMode::English);
        updateUI(ic);
        instance_->showInputMethodInformation(ic);
    }
}

void ChewingEngine::keyEvent(const InputMethodEntry &entry,''')

replace('src/eim.cpp', 'void ChewingEngine::populateConfig() {',
        'void ChewingEngine::populateConfig() {\n    resetDoubleShift();')
with (p / 'po' / 'zh_TW.po').open('a') as translations:
    translations.write('\nmsgid "Double Shift toggles Chinese/English"\n'
                       'msgstr "連按兩次 Shift 切換中英文"\n\n'
                       'msgid "Double Shift interval (ms)"\n'
                       'msgstr "連按兩次 Shift 的間隔（毫秒）"\n')

# Apply changed feature switches immediately through the normal settings API.
# populateConfig already resets the double-Shift gesture; F snapshots stay fixed.
replace('src/eim.h', '        populateConfig();\n        safeSaveAsIni',
        '        populateConfig();\n        loadFeatureConfigs();\n        safeSaveAsIni')
# Portable typing preferences; keep this final stage independent of platform UI.
from patch_typing_settings import apply as apply_typing_settings
apply_typing_settings(replace, p)

# Caps Lock mode has priority over application defaults.
replace('src/eim.cpp', '    if (*config_.EnableAppInputRules &&',
        '    if (!*config_.EnableCapsLock && *config_.EnableAppInputRules &&')

replace('src/eim.cpp', 'void ChewingEngine::activate(const InputMethodEntry &,\n                             InputContextEvent &event) {',
        'void ChewingEngine::activate(const InputMethodEntry &,\n                             InputContextEvent &event) {\n'
        '    lexicon_.loadManagedFromFile((getAiChewingDataDir() / "managed-lexicon" / "active.json").string());')
from patch_initial_letter_hold import apply as apply_initial_letter_hold
apply_initial_letter_hold(replace, p)

from patch_f_unmapped import apply as apply_f_unmapped
apply_f_unmapped(replace)
# Windows 1.5 input settings: explicit engine shortcuts and physical English maps.
replace('src/eim.cpp', '#include <fcitx/statusarea.h>', '#include <fcitx/statusarea.h>\n#include <fcitx/action.h>')
shutil.copy2(adapter_root / 'include/fcitx5_shortcuts.h', p / 'src/fcitx5_shortcuts.h')
replace('src/eim.h', '#include "fcitx5_engineering_lexicon.h"',
        '#include "fcitx5_engineering_lexicon.h"\n#include "fcitx5_shortcuts.h"')
replace('src/eim.h', '    Option<bool> EnableAppInputRules{',
        '    Option<int, IntConstrain> SimulateEnglishLayout{\n'
        '        this, "SimulateEnglishLayout", _("Simulated English Layout (0-6)"), 0, IntConstrain(0, 6)};\n'
        '    Option<bool> EnableAppInputRules{')
replace('src/eim.h', '    void observeDoubleShift(KeyEvent &event);',
        '    bool handleCustomShortcut(KeyEvent &event);\n'
        '    bool forgetSelectedPhrase(InputContext *ic);\n'
        '    char fEnglishReplay_ = \'f\';\n'
        '    void observeDoubleShift(KeyEvent &event);')
replace('src/eim.cpp', '    // Check Ollama suggestion accept (Tab) or trigger (Ctrl+Alt+Space)',
        '    if (handleCustomShortcut(keyEvent)) return;\n\n'
        '    // Check Ollama suggestion accept (Tab) or trigger (Ctrl+Alt+Space)')
replace('src/eim.cpp', '                fPreviewText_ = fReusesReading_ ? std::string() : computeNativeFPreview();',
        '''                fEnglishReplay_ = chewing_kanata::simulatedEnglish(*config_.SimulateEnglishLayout,
                    keyEvent.origKey().code(), false,
                    keyEvent.rawKey().states().test(KeyState::CapsLock), ic->frontend()).value_or('f');
                fPreviewText_ = fReusesReading_ ? std::string() : computeNativeFPreview();
                if (chewing_get_ChiEngMode(context_.get()) == SYMBOL_MODE)
                    fPreviewText_ = std::string(1, fEnglishReplay_);''')
replace('src/eim.cpp', "    chewing_handle_Default(ctx, 'f');\n    if (chewing_commit_Check(ctx)) {",
        "    chewing_handle_Default(ctx, chewing_get_ChiEngMode(ctx) == SYMBOL_MODE ? fEnglishReplay_ : 'f');\n    if (chewing_commit_Check(ctx)) {")
replace('src/eim.cpp', '        int scan_code = keyEvent.key().sym() & 0xff;',
        '''        int scan_code = keyEvent.key().sym() & 0xff;
        if (chewing_get_ChiEngMode(ctx) == SYMBOL_MODE &&
            !ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive) &&
            !keyEvent.rawKey().states().testAny(KeyStates{KeyState::Ctrl, KeyState::Alt, KeyState::Super}) &&
            !(keyEvent.rawKey().states().test(KeyState::Shift) && keyEvent.key().sym() == FcitxKey_F)) {
            if (auto mapped = chewing_kanata::simulatedEnglish(*config_.SimulateEnglishLayout,
                    keyEvent.origKey().code(), keyEvent.rawKey().states().test(KeyState::Shift),
                    keyEvent.rawKey().states().test(KeyState::CapsLock), ic->frontend())) scan_code = *mapped;
        }''')
replace('src/eim.cpp', 'void ChewingEngine::resetDoubleShift() {', r'''bool ChewingEngine::forgetSelectedPhrase(InputContext *ic) {
    auto *list = dynamic_cast<ChewingCandidateList *>(ic->inputPanel().candidateList().get());
    if (!list || list->cursorIndex() < 0 || list->cursorIndex() >= list->size() ||
        !asciiComp_.empty()) return false;
    if (!dynamic_cast<const ChewingCandidateWord *>(&list->candidate(list->cursorIndex()))) return false;
    const auto phrase = list->candidate(list->cursorIndex()).text().toString();
    const int length = static_cast<int>(utf8::length(phrase));
    const int phoneCount = chewing_get_phoneSeqLen(context_.get());
    // The C API phone sequence omits punctuation. Reject mixed buffers because
    // it does not expose the symbol-to-phone index map. Never guess a reading.
    if (phoneCount != chewing_buffer_Len(context_.get()) || length <= 0) return false;
    const auto span = chewing_kanata::nativeCandidateSpanStart(context_.get(), length);
    if (!span) return false;
    const int begin = *span;
    UniqueCPtr<unsigned short, chewing_free> phones(chewing_get_phoneSeq(context_.get()));
    if (!phones) return false;
    std::string reading;
    for (int i=begin; i<begin+length; ++i) {
        char syllable[32]{};
        if (!phones.get()[i] || chewing_phone_to_bopomofo(phones.get()[i], syllable, sizeof(syllable)) < 0 || !*syllable) return false;
        if (!reading.empty()) reading += ' ';
        reading += syllable;
    }
    if (chewing_userphrase_lookup(context_.get(), phrase.c_str(), reading.c_str()) != 1) return false;
    chewing_userphrase_remove(context_.get(), phrase.c_str(), reading.c_str());
    if (chewing_userphrase_lookup(context_.get(), phrase.c_str(), reading.c_str()) != 0) return false;
    chewing_cand_close(context_.get());
    chewing_cand_open(context_.get());
    updateUI(ic);
    return true;
}

bool ChewingEngine::handleCustomShortcut(KeyEvent &event) {
    auto *ic = event.inputContext();
    if (event.isRelease() || ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) return false;
    const auto bindings = chewing_kanata::loadShortcuts((getAiChewingConfigDir()/"keybindings.json").string());
    for (const auto &binding : bindings) {
        if (!chewing_kanata::shortcutMatches(binding, event.rawKey())) continue;
        // A configured shortcut must not erase or replay an active F gesture.
        if (fHold_.ownsKeyUp() || fPreviewActive_ || fHold_.phase()!=chewing_kanata::FHoldPhase::Idle) return false;
        if (event.rawKey().states().test(KeyState::Repeat)) { event.filterAndAccept(); return true; }
        bool done = false;
        if (binding.action == "text") {
            const char *reading = chewing_bopomofo_String_static(context_.get());
            if (reading && *reading) return false;
            if (!asciiComp_.empty()) { ic->commitString(asciiComp_.display()); asciiComp_.clear(); }
            if (chewing_buffer_Check(context_.get())) {
                chewing_commit_preedit_buf(context_.get());
                if (chewing_commit_Check(context_.get())) {
                    UniqueCPtr<char, chewing_free> text(chewing_commit_String(context_.get()));
                    if (text) ic->commitString(text.get());
                }
            }
            ic->commitString(binding.param); updateUI(ic); done = true;
        } else if (binding.action == "toggle_simplified_chinese") {
            if (!canToggleInternalMode(ic)) return false;
            chttrans();
            if (auto *action=instance_->userInterfaceManager().lookupAction("chttrans")) {
                action->activate(ic); done=true;
            }
        } else if (binding.action == "toggle_hsu_keyboard") {
            if (!canToggleInternalMode(ic)) return false;
            config_.Layout.setValue(*config_.Layout==ChewingLayout::Hsu ? ChewingLayout::Default : ChewingLayout::Hsu);
            populateConfig(); updateUI(ic); done=true;
        } else if (binding.action == "selecting_unlearn_phrase") {
            done=forgetSelectedPhrase(ic);
            if (!done && ic->inputPanel().candidateList()) {
                ic->inputPanel().setAuxUp(Text("此候選無可精確移除的私人詞彙；原詞庫保留"));
                ic->updateUserInterface(UserInterfaceComponent::InputPanel);
                event.filterAndAccept(); return true;
            }
        }
        if (done) { resetDoubleShift(); event.filterAndAccept(); return true; }
        return false;
    }
    return false;
}

void ChewingEngine::resetDoubleShift() {''')

from patch_native_selection import apply_native_selection
apply_native_selection(p)

# Windows 1.5 new-install defaults. Existing saved Fcitx settings still load normally.
replace('src/eim.h', '_("Page Size"), 10,', '_("Page Size"), 9,')
replace('src/eim.h', '_("Backward phrase choice"), true};', '_("Backward phrase choice"), false};')
replace('src/eim.h', '_("Automatically shift cursor"), false};', '_("Automatically shift cursor"), true};')
replace('src/eim.h', '_("Space as selection key"), true};', '_("Space as selection key"), false};')

from patch_recovery import apply as apply_recovery
apply_recovery(replace)

from patch_ascii_f_hold import apply as apply_ascii_f_hold
apply_ascii_f_hold(replace)

from patch_app_settings_entry import apply as apply_app_settings_entry
apply_app_settings_entry(replace)

from patch_letter_variants import apply as apply_letter_variants
apply_letter_variants(replace)
