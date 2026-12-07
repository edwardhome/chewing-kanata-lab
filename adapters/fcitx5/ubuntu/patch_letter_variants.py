"""Load editable single-letter alternatives and keep the selected page visible."""


def apply(replace):
    replace('src/eim.cpp',
        '        lexicon_.resetEnglishAndEngineering(*config_.EnableEngineeringLexicon);',
        '''        lexicon_.resetEnglishAndEngineering(*config_.EnableEngineeringLexicon);
        std::filesystem::path letterDefaults;
        Dl_info letterModule{};
        if (dladdr(reinterpret_cast<void *>(&getAiChewingDataDir), &letterModule) &&
            letterModule.dli_fname) {
            letterDefaults = std::filesystem::path(letterModule.dli_fname).parent_path() /
                             "resources" / "letter-variants.default.json";
        }
        lexicon_.loadLetterVariants(letterDefaults.string(),
                                   (cfgDir / "letter-variants.json").string());''')
    replace('src/eim.cpp',
        '''        std::string aux = "Tab: ";
        for (size_t i = 0; i < asciiComp_.candidates().size() && i < 5; ++i) {
            if (i > 0) aux += " | ";
            if (i == asciiComp_.selectedIndex()) aux += "[" + asciiComp_.candidates()[i] + "]";
            else aux += asciiComp_.candidates()[i];
        }''',
        '''        const auto &choices = asciiComp_.candidates();
        const size_t selected = asciiComp_.selectedIndex();
        const size_t pageStart = (selected / 5) * 5;
        std::string aux = "Tab / ↑↓: " + std::to_string(selected + 1) + "/" +
                          std::to_string(choices.size()) + " ";
        for (size_t i = pageStart; i < choices.size() && i < pageStart + 5; ++i) {
            if (i > pageStart) aux += " | ";
            if (i == selected) aux += "[" + choices[i] + "]";
            else aux += choices[i];
        }''')
