"""Expose the complete GTK preferences from the original Fcitx schema."""


def apply(replace):
    replace('src/eim.h', 'std::string aiChewingLocaleDir();', r'''std::string aiChewingLocaleDir();

// ExternalOption has no URI setter; provide a schema-only per-instance URI.
class AiChewingSettingsOption : public ExternalOption {
public:
    using ExternalOption::ExternalOption;
    void setCommand(std::string command) { command_ = std::move(command); }
    void dumpDescription(RawConfig &config) const override {
        ExternalOption::dumpDescription(config);
        config.setValueByPath("External", command_);
    }
private:
    std::string command_;
};''')
    replace('src/eim.h',
            '    ChewingConfig,\n',
            '    ChewingConfig,\n'
            '    AiChewingSettingsOption OpenCompleteSettings{\n'
            '        this, "OpenCompleteSettings",\n'
            '        "開啟完整設定（APP／F 分層／詞庫）", ""};\n')
    replace('src/eim.cpp', '    reloadConfig();',
            '    config_.OpenCompleteSettings.setCommand(aiChewingSettingsCommand());\n'
            '    reloadConfig();')
    replace('src/eim.cpp', 'std::string aiChewingLocaleDir() {',
            r'''std::string aiChewingSettingsCommand() {
    // Fcitx configtool launches non-fcitx External options using
    // QProcess::splitCommand, without a shell. Resolve this loaded module only.
    Dl_info info{};
    if (!dladdr(reinterpret_cast<void *>(&aiChewingSettingsCommand), &info) ||
        !info.dli_fname) {
        return {};
    }
    const auto script = std::filesystem::path(info.dli_fname).parent_path() /
                        "resources/ai_chewing_settings.py";
    std::error_code error;
    if (!script.is_absolute() ||
        !std::filesystem::is_regular_file(script, error) || error) {
        return {};
    }
    std::string quoted = "\"";
    for (const char ch : script.string()) {
        // QProcess uses three double quotes for a literal double quote.
        if (ch == '"') {
            quoted += "\"\"\"";
        } else {
            quoted += ch;
        }
    }
    quoted += "\"";
    return "/usr/bin/python3 -B " + quoted;
}

std::string aiChewingLocaleDir() {''')
