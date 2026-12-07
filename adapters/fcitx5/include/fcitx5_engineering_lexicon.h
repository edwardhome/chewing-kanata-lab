// SPDX-License-Identifier: MIT
#ifndef FCITX5_ENGINEERING_LEXICON_H
#define FCITX5_ENGINEERING_LEXICON_H

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace chewing_kanata {

// Same 50,000-word corpus and prefix/case/rank contract as Windows 1.5.0.
class CommonEnglishLexicon {
public:
    bool loadFromFile(const std::string &path);
    bool loadFromTsv(const std::string &data);
    void clear();
    size_t size() const { return entries_.size(); }
    std::vector<std::string> completions(const std::string &prefix, size_t limit = 16) const;
private:
    struct Entry { std::string word; uint16_t rank; };
    using Top = std::array<uint16_t, 16>;
    std::vector<Entry> entries_;
    std::array<Top, 26 * 26> short_{};
    static size_t bucket(const std::string &prefix);
    void insert(Top &top, uint16_t index) const;
};

struct EngineeringTerm {
    std::string id;
    std::string category;
    std::vector<std::string> aliases;
    std::vector<std::string> outputs;
    std::string annotation;
};

/**
 * @brief Engineering & technical lexicon supporting system + user terms.
 *
 * Strictly isolated from upstream ~/.local/share/chewing.
 * Loads policy-core/resources/engineering-terms.json (version 1) and
 * user overrides/additions from XDG_DATA_HOME/ai-chewing/engineering-terms.user.json.
 */
class EngineeringLexicon {
public:
    EngineeringLexicon();

    bool loadFromJson(const std::string &jsonStr, bool isUser = false);
    bool loadFromFile(const std::string &path, bool isUser = false);
    void clearUserTerms();
    void resetEnglishAndEngineering(bool enabled);
    bool loadCommonEnglish(const std::string &path) { return commonEnglish_.loadFromFile(path); }
    bool loadManagedFromFile(const std::string &path);
    std::vector<std::string> managedChinese(const std::string &reading) const;
    void clearCommonEnglish() { commonEnglish_.clear(); }
    size_t commonEnglishCount() const { return commonEnglish_.size(); }

    // A complete user table replaces the packaged defaults; malformed tables
    // disable this feature only, without changing any user file.
    bool loadLetterVariants(const std::string &defaultPath, const std::string &userPath);
    bool loadLetterVariantsFromJson(const std::string &json);
    std::optional<std::vector<std::string>> singleLetterVariants(const std::string &raw) const;
    std::vector<std::string> completions(const std::string &prefix, size_t maxResults = 8) const;
    std::optional<std::string> annotationFor(const std::string &output) const;
    std::string exportUserTermsJson() const;

    size_t systemTermCount() const { return systemTerms_.size(); }
    size_t userTermCount() const { return userTerms_.size(); }

private:
    bool loadManagedSnapshot(const std::string &path);
    bool englishAndEngineeringEnabled_ = true;
    CommonEnglishLexicon commonEnglish_;
    bool letterVariantsEnabled_ = false;
    std::array<std::vector<std::string>, 26> letterVariants_;
    std::vector<EngineeringTerm> systemTerms_;
    std::vector<EngineeringTerm> userTerms_;
    std::vector<EngineeringTerm> managedTerms_;
    std::vector<EngineeringTerm> managedChinese_;


    void loadBuiltinFallback();
};

/**
 * @brief ASCII / Shift-letter English word & engineering term composition state.
 * Mirrors policy-core/src/shift_letter.rs (ASCIIComposition).
 */
class ASCIIComposition {
public:
    ASCIIComposition() = default;
    ASCIIComposition(const std::string &raw,
                     const EngineeringLexicon &lexicon,
                     std::optional<size_t> cursor = std::nullopt,
                     size_t selectedIndex = 0);

    const std::string &raw() const { return raw_; }
    size_t cursor() const { return cursor_; }
    size_t selectedIndex() const { return selectedIndex_; }
    const std::vector<std::string> &candidates() const { return candidates_; }
    const std::string &display() const;

    bool insert(const std::string &literal, const EngineeringLexicon &lexicon);
    bool insertLayerSymbols(const std::string &literal, const EngineeringLexicon &lexicon);
    bool backspace(const EngineeringLexicon &lexicon);
    bool cycle(int direction, const EngineeringLexicon &lexicon);
    bool select(size_t index, const EngineeringLexicon &lexicon);
    void clear();
    bool empty() const { return raw_.empty(); }

private:
    std::string raw_;
    size_t cursor_ = 0;
    size_t selectedIndex_ = 0;
    std::vector<std::string> candidates_;

    void rebuildCandidates(const EngineeringLexicon &lexicon);
};

} // namespace chewing_kanata

#endif // FCITX5_ENGINEERING_LEXICON_H
