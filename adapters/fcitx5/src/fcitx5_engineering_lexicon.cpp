// SPDX-License-Identifier: MIT
#include "fcitx5_engineering_lexicon.h"
#include "fcitx5_json.h"
#include "fcitx5_sha256.h"
#include <filesystem>

#include <algorithm>
#include <cctype>
#include <charconv>
#include <limits>
#include <fstream>
#include <sstream>
#include <unordered_set>

namespace chewing_kanata {

namespace {

constexpr size_t MAX_ASCII_COMP_LEN = 256;

std::string toLowerAscii(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return s;
}

bool startsWithCaseInsensitive(const std::string &haystack, const std::string &needleLower) {
    if (needleLower.empty() || haystack.size() < needleLower.size()) {
        return false;
    }
    for (size_t i = 0; i < needleLower.size(); ++i) {
        if (static_cast<char>(std::tolower(static_cast<unsigned char>(haystack[i]))) != needleLower[i]) {
            return false;
        }
    }
    return true;
}

// Count complete printable Unicode scalars; layer insertion must not corrupt UTF-8.
std::optional<size_t> printableScalarCount(const std::string &text, bool letterVariant = false) {
    size_t count = 0;
    for (size_t i = 0; i < text.size();) {
        const auto lead = static_cast<unsigned char>(text[i]);
        uint32_t code = 0, minimum = 0;
        size_t width = 0;
        if (lead < 0x80) { code = lead; width = 1; }
        else if (lead >= 0xC2 && lead <= 0xDF) { code = lead & 0x1F; width = 2; minimum = 0x80; }
        else if (lead >= 0xE0 && lead <= 0xEF) { code = lead & 0x0F; width = 3; minimum = 0x800; }
        else if (lead >= 0xF0 && lead <= 0xF4) { code = lead & 7; width = 4; minimum = 0x10000; }
        else return std::nullopt;
        if (i + width > text.size()) return std::nullopt;
        for (size_t j = 1; j < width; ++j) {
            const auto byte = static_cast<unsigned char>(text[i+j]);
            if ((byte & 0xC0) != 0x80) return std::nullopt;
            code = (code << 6) | (byte & 0x3F);
        }
        if (code < minimum || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF) ||
            code < 0x20 || (code >= 0x7F && code <= 0x9F)) return std::nullopt;
        if (letterVariant &&
            (code == 0x20 || code == 0xA0 || code == 0x1680 ||
             (code >= 0x2000 && code <= 0x200F) ||
             (code >= 0x2028 && code <= 0x202F) || code == 0x205F ||
             (code >= 0x2060 && code <= 0x206F) || code == 0x3000 ||
             code == 0xAD || code == 0x61C || code == 0xFEFF)) {
            return std::nullopt;
        }
        i += width; ++count;
    }
    return count;
}

bool isAllowedAsciiOrDegree(const std::string &s) {
    size_t i = 0;
    while (i < s.size()) {
        uint8_t b0 = static_cast<uint8_t>(s[i]);
        if (b0 >= 32 && b0 <= 126) {
            ++i;
        } else if (b0 == 0xC2 && i + 1 < s.size() && static_cast<uint8_t>(s[i + 1]) == 0xB0) {
            // UTF-8 '°' (U+00B0)
            i += 2;
        } else {
            return false;
        }
    }
    return true;
}

std::optional<std::vector<EngineeringTerm>> parseTermsDocument(const std::string &jsonStr) {
    auto root = parseJson(jsonStr, 2 * 1024 * 1024);
    if (!root || !root->isObject()) return std::nullopt;
    const auto *ver = root->get("version");
    const auto *terms = root->get("terms");
    if (!ver || !terms || !ver->isInt() || ver->asInt() != 1 || !terms->isArray()) return std::nullopt;

    std::vector<EngineeringTerm> out;
    for (const auto &item : *terms->asArray()) {
        if (!item.isObject()) return std::nullopt;
        EngineeringTerm term;
        if (auto *id = item.get("id"); id && id->isString()) term.id = *id->asString();
        if (auto *cat = item.get("category"); cat && cat->isString()) term.category = *cat->asString();
        if (auto *ann = item.get("annotation"); ann && ann->isString()) term.annotation = *ann->asString();
        if (auto *aliases = item.get("aliases"); aliases && aliases->isArray()) {
            for (const auto &a : *aliases->asArray()) {
                if (a.isString() && !a.asString()->empty()) {
                    term.aliases.push_back(*a.asString());
                } else return std::nullopt;
            }
        }
        if (auto *outputs = item.get("outputs"); outputs && outputs->isArray()) {
            for (const auto &o : *outputs->asArray()) {
                if (o.isString() && !o.asString()->empty()) {
                    term.outputs.push_back(*o.asString());
                } else return std::nullopt;
            }
        }
        if (!term.aliases.empty() && !term.outputs.empty()) {
            out.push_back(std::move(term));
        } else return std::nullopt;
    }
    return out;
}

} // namespace

void CommonEnglishLexicon::clear() {
    entries_.clear();
    for (auto &top : short_) top.fill(std::numeric_limits<uint16_t>::max());
}

size_t CommonEnglishLexicon::bucket(const std::string &prefix) {
    return (prefix[0] - 'a') * 26 + prefix[1] - 'a';
}

void CommonEnglishLexicon::insert(Top &top, uint16_t index) const {
    const auto empty = std::numeric_limits<uint16_t>::max();
    auto it = std::find_if(top.begin(), top.end(), [&](uint16_t i) {
        return i == empty || entries_[index].rank < entries_[i].rank;
    });
    if (it != top.end()) {
        std::move_backward(it, top.end() - 1, top.end());
        *it = index;
    }
}

bool CommonEnglishLexicon::loadFromFile(const std::string &path) {
    clear();
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file || file.tellg() < 0 || file.tellg() > 2 * 1024 * 1024) return false;
    const auto size = static_cast<size_t>(file.tellg());
    std::string data(size, '\0');
    file.seekg(0);
    if (!file.read(data.data(), static_cast<std::streamsize>(size))) return false;
    return loadFromTsv(data);
}

bool CommonEnglishLexicon::loadFromTsv(const std::string &data) {
    clear();
    if (data.empty() || data.size() > 2 * 1024 * 1024 || data.back() != '\n') return false;
    constexpr size_t count = 50000;
    std::vector<Entry> entries;
    entries.reserve(count);
    std::vector<bool> ranks(count, false);
    size_t offset = 0;
    while (offset < data.size()) {
        const size_t end = data.find('\n', offset);
        const size_t tab = data.find('\t', offset);
        if (end == std::string::npos || tab == std::string::npos || tab >= end) return false;
        std::string word = data.substr(offset, tab - offset);
        unsigned rank = count;
        const auto parsed = std::from_chars(data.data() + tab + 1, data.data() + end, rank);
        if (entries.size() >= count || word.size() < 2 || word.size() > 32 ||
            !std::all_of(word.begin(), word.end(), [](char c) { return c >= 'a' && c <= 'z'; }) ||
            parsed.ec != std::errc{} || parsed.ptr != data.data() + end || rank >= count || ranks[rank] ||
            (!entries.empty() && entries.back().word >= word)) return false;
        ranks[rank] = true;
        entries.push_back({std::move(word), static_cast<uint16_t>(rank)});
        offset = end + 1;
    }
    if (entries.size() != count) return false;
    entries_ = std::move(entries);
    for (size_t i = 0; i < entries_.size(); ++i) {
        if (entries_[i].word.size() > 2) insert(short_[bucket(entries_[i].word)], static_cast<uint16_t>(i));
    }
    return true;
}

std::vector<std::string> CommonEnglishLexicon::completions(const std::string &prefix, size_t limit) const {
    if (entries_.empty() || limit == 0 || prefix.size() < 2 || prefix.size() > 32) return {};
    const auto lowerChar = [](char c) { return c >= 'a' && c <= 'z'; };
    const auto upperChar = [](char c) { return c >= 'A' && c <= 'Z'; };
    const bool lowerCase = std::all_of(prefix.begin(), prefix.end(), lowerChar);
    const bool upper = std::all_of(prefix.begin(), prefix.end(), upperChar);
    const bool title = upperChar(prefix[0]) && std::all_of(prefix.begin() + 1, prefix.end(), lowerChar);
    if (!(lowerCase || upper || title)) return {};
    const auto lower = toLowerAscii(prefix);
    Top top;
    top.fill(std::numeric_limits<uint16_t>::max());
    if (lower.size() == 2) top = short_[bucket(lower)];
    else {
        auto begin = std::lower_bound(entries_.begin(), entries_.end(), lower,
            [](const Entry &entry, const std::string &key) { return entry.word < key; });
        for (auto it = begin; it != entries_.end() && it->word.compare(0, lower.size(), lower) == 0; ++it) {
            if (it->word.size() > lower.size()) insert(top, static_cast<uint16_t>(it - entries_.begin()));
        }
    }
    std::vector<std::string> results;
    for (auto i : top) {
        if (i == std::numeric_limits<uint16_t>::max() || results.size() >= limit) break;
        auto suffix = entries_[i].word.substr(prefix.size());
        if (upper) for (char &c : suffix) c = static_cast<char>(c - 'a' + 'A');
        results.push_back(prefix + suffix);
    }
    return results;
}

EngineeringLexicon::EngineeringLexicon() {
    loadBuiltinFallback();
}

void EngineeringLexicon::loadBuiltinFallback() {
    systemTerms_ = {
        {"1.1.1", "electronics", {"i2c", "I2C"}, {"I²C", "I2C"}, "內部整合電路匯流排"},
        {"1.1.2", "electronics", {"spi", "SPI"}, {"SPI"}, "串列周邊介面"},
        {"1.1.3", "electronics", {"uart", "UART"}, {"UART"}, "通用非同步收發傳輸器"},
        {"2.1.1", "software", {"grpc", "gRPC"}, {"gRPC"}, "高效能 RPC 框架"},
        {"2.1.2", "software", {"k8s", "kubernetes"}, {"Kubernetes", "k8s"}, "容器編排平台"},
        {"2.1.3", "software", {"cmake", "CMake"}, {"CMake"}, "跨平台建置系統"},
        {"2.1.4", "software", {"fcitx5", "Fcitx5"}, {"Fcitx5"}, "Linux 輸入法框架"},
    };
}

bool EngineeringLexicon::loadFromJson(const std::string &jsonStr, bool isUser) {
    auto parsed = parseTermsDocument(jsonStr);
    if (!parsed) {
        return false;
    }
    if (isUser) {
        userTerms_ = std::move(*parsed);
    } else {
        systemTerms_ = std::move(*parsed);
    }
    return true;
}

bool EngineeringLexicon::loadFromFile(const std::string &path, bool isUser) {
    std::ifstream ifs(path);
    if (!ifs) return false;
    std::ostringstream ss;
    ss << ifs.rdbuf();
    return loadFromJson(ss.str(), isUser);
}

bool EngineeringLexicon::loadManagedFromFile(const std::string &path) {
    std::error_code error;
    const auto file = std::filesystem::path(path);
    if (std::filesystem::is_symlink(file, error)) return false;
    for (auto parent = file.parent_path(); !parent.empty(); parent = parent.parent_path()) {
        if (std::filesystem::is_symlink(parent, error)) return false;
        if (parent == parent.root_path()) break;
    }
    const auto backup = (file.parent_path() / "backup.json").string();
    if (!std::filesystem::exists(file, error) && !std::filesystem::exists(backup, error)) {
        if (error) return false;
        managedTerms_.clear(); managedChinese_.clear(); return true;
    }
    if (loadManagedSnapshot(path)) return true;
    return loadManagedSnapshot(backup);
}

bool EngineeringLexicon::loadManagedSnapshot(const std::string &path) {
    // Only a locally approved atomic state is read, never an exchange file or
    // native Chewing database. A malformed reload preserves the last valid index.
    std::error_code error;
    if (std::filesystem::is_symlink(path, error)) return false;
    if (!std::filesystem::exists(path, error)) return false;
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file || file.tellg() < 0 || file.tellg() > 16 * 1024 * 1024) return false;
    std::string data(static_cast<size_t>(file.tellg()), '\0');
    file.seekg(0);
    if (!file.read(data.data(), static_cast<std::streamsize>(data.size()))) return false;
    auto root = parseJson(data, 16 * 1024 * 1024);
    if (!root || !root->isObject()) return false;
    auto string = [](const JsonValue *v) -> const std::string * { return v ? v->asString() : nullptr; };
    const auto *format = string(root->get("format"));
    const auto *enabled = root->get("enabled");
    const auto *approved = root->get("locally_approved");
    const auto *value = root->get("value");
    const auto *checksum = string(root->get("checksum"));
    if (!format || *format != "ai-chewing.managed.v1" || !enabled || !enabled->isBool() ||
        !approved || approved->asBool() != true || !value || !checksum ||
        sha256(dumpJson(*value)) != *checksum) return false;
    const auto *document = value->get("document");
    const auto *entries = document ? document->get("entries") : nullptr;
    if (!entries || !entries->isArray() || entries->asArray()->size() > 20000) return false;
    std::vector<EngineeringTerm> terms, chinese;
    std::unordered_set<std::string> ids;
    for (const auto &entry : *entries->asArray()) {
        const auto *kind = string(entry.get("term_type"));
        const auto *reading = string(entry.get("reading"));
        const auto *output = string(entry.get("text"));
        const auto *id = string(entry.get("entry_id"));
        const auto *review = entry.get("review");
        const auto *status = review ? string(review->get("status")) : nullptr;
        if (!kind || !reading || !output || !id || !status || output->empty() ||
            !ids.insert(*id).second) return false;
        std::string identity;
        for (auto *field : {kind, reading, output}) {
            const uint64_t len = field->size();
            for (int n=7; n>=0; --n) identity.push_back(static_cast<char>(len >> (n*8)));
            identity += *field;
        }
        if (sha256(identity) != *id) return false;
        const auto *annotation = string(entry.get("annotation"));
        EngineeringTerm term{*id, "managed-exact", {*reading}, {*output}, annotation ? *annotation : ""};
        if (*kind == "zh_phrase") {
            if (*status != "rejected") chinese.push_back(std::move(term));
        } else {
            if ((*kind != "english_term" && *kind != "technical_alias" && *kind != "unicode_mapping") ||
                reading->size() < 2 || reading->size() > 64 ||
                !std::all_of(reading->begin(), reading->end(), [](unsigned char c){return c>=33&&c<=126;})) return false;
            if (*status != "rejected") terms.push_back(std::move(term));
        }
    }
    if (!*enabled->asBool()) { terms.clear(); chinese.clear(); }
    managedTerms_ = std::move(terms); managedChinese_ = std::move(chinese);
    return true;
}

std::vector<std::string> EngineeringLexicon::managedChinese(const std::string &reading) const {
    std::vector<std::string> result;
    for (const auto &term : managedChinese_) {
        if (term.aliases[0] == reading && std::find(result.begin(), result.end(), term.outputs[0]) == result.end()) result.push_back(term.outputs[0]);
        if (result.size() == 8) break;
    }
    return result;
}

void EngineeringLexicon::resetEnglishAndEngineering(bool enabled) {
    englishAndEngineeringEnabled_ = enabled;
    systemTerms_.clear(); userTerms_.clear(); commonEnglish_.clear();
    if (enabled) loadBuiltinFallback();
}

void EngineeringLexicon::clearUserTerms() {
    userTerms_.clear();
}

bool EngineeringLexicon::loadLetterVariantsFromJson(const std::string &json) {
    letterVariantsEnabled_ = false;
    for (auto &row : letterVariants_) row.clear();
    const auto root = parseJson(json, 65536, true);
    if (!root || !root->isObject() || root->asObject()->size() != 3) return false;
    const auto *version = root->get("version");
    const auto *enabled = root->get("enabled");
    const auto *letters = root->get("letters");
    if (!version || !version->isInt() || version->asInt() != 1 ||
        !enabled || !enabled->isBool() || !letters || !letters->isObject() ||
        letters->asObject()->size() != 26) return false;
    std::array<std::vector<std::string>, 26> table;
    for (size_t index = 0; index < table.size(); ++index) {
        const auto *values = letters->get(std::string(1, static_cast<char>('a' + index)));
        if (!values || !values->isArray() || values->asArray()->size() > 64) return false;
        std::unordered_set<std::string> seen;
        for (const auto &value : *values->asArray()) {
            if (!value.isString()) return false;
            const auto &text = *value.asString();
            if (text.empty() || text.size() > 32) return false;
            const auto count = printableScalarCount(text, true);
            if (!count || *count > 8 || !seen.insert(text).second) return false;
            table[index].push_back(text);
        }
    }
    letterVariants_ = std::move(table);
    letterVariantsEnabled_ = *enabled->asBool();
    return true;
}

bool EngineeringLexicon::loadLetterVariants(const std::string &defaultPath,
                                            const std::string &userPath) {
    letterVariantsEnabled_ = false;
    for (auto &row : letterVariants_) row.clear();
    std::error_code error;
    auto status = std::filesystem::symlink_status(userPath, error);
    // Only an absent user file permits packaged defaults. Preserve broken
    // symlinks, directories, unreadable and invalid files by disabling variants.
    const bool absent = status.type() == std::filesystem::file_type::not_found;
    if (error && error != std::errc::no_such_file_or_directory) return false;
    const auto path = absent ? defaultPath : userPath;
    error.clear();
    status = std::filesystem::symlink_status(path, error);
    if (error || !std::filesystem::is_regular_file(status)) return false;
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file || file.tellg() < 0 || file.tellg() > 65536) return false;
    std::string json(static_cast<size_t>(file.tellg()), '\0');
    file.seekg(0);
    if (!file.read(json.data(), static_cast<std::streamsize>(json.size()))) return false;
    return loadLetterVariantsFromJson(json);
}

std::optional<std::vector<std::string>> EngineeringLexicon::singleLetterVariants(
    const std::string &raw) const {
    if (raw.size() != 1 ||
        !((raw[0] >= 'A' && raw[0] <= 'Z') || (raw[0] >= 'a' && raw[0] <= 'z'))) {
        return std::nullopt;
    }
    if (!englishAndEngineeringEnabled_ || !letterVariantsEnabled_) {
        return std::vector<std::string>{};
    }
    const auto lower = raw[0] >= 'A' && raw[0] <= 'Z' ? raw[0] + ('a' - 'A') : raw[0];
    std::vector<std::string> result;
    for (const auto &candidate : letterVariants_[lower - 'a']) {
        if (candidate != raw) result.push_back(candidate);
    }
    return result;
}

std::vector<std::string> EngineeringLexicon::completions(const std::string &prefix,
                                                         size_t maxResults) const {
    if (prefix.empty() || maxResults == 0) {
        return {};
    }
    maxResults = std::min<size_t>(maxResults, 8);
    const std::string lowerPrefix = toLowerAscii(prefix);
    const bool numeric = std::any_of(prefix.begin(), prefix.end(), [](unsigned char c) {
        return c >= '0' && c <= '9';
    });
    bool exactNumeric = false;
    auto matches = [&](const std::string &candidate) {
        return numeric && exactNumeric ? toLowerAscii(candidate) == lowerPrefix
                       : startsWithCaseInsensitive(candidate, lowerPrefix);
    };
    std::vector<std::string> results;
    std::unordered_set<std::string> seen{prefix};

    auto collect = [&](const std::vector<EngineeringTerm> &list) {
        for (const auto &term : list) {
            exactNumeric = term.category == "materials";
            bool matched = false;
            for (const auto &alias : term.aliases) {
                if (term.category == "managed-exact" ? toLowerAscii(alias) == lowerPrefix : matches(alias)) {
                    matched = true;
                    break;
                }
            }
            if (!matched && term.category != "managed-exact") {
                for (const auto &out : term.outputs) {
                    if (matches(out)) {
                        matched = true;
                        break;
                    }
                }
            }
            if (matched) {
                for (const auto &out : term.outputs) {
                    if (seen.insert(out).second) {
                        results.push_back(out);
                        if (results.size() >= maxResults) return;
                    }
                }
            }
        }
    };

    // User terms take precedence over system terms.
    if (englishAndEngineeringEnabled_) {
        collect(userTerms_);
        if (results.size() < maxResults) collect(systemTerms_);
    }
    if (results.size() < maxResults) collect(managedTerms_);
    // General English fills only unused slots; technical/user order is unchanged.
    if (englishAndEngineeringEnabled_ && results.size() < maxResults) {
        for (const auto &word : commonEnglish_.completions(prefix)) {
            if (seen.insert(word).second) results.push_back(word);
            if (results.size() == maxResults) break;
        }
    }
    return results;
}

std::optional<std::string> EngineeringLexicon::annotationFor(const std::string &output) const {
    auto findIn = [&](const std::vector<EngineeringTerm> &list) -> std::optional<std::string> {
        for (const auto &term : list) {
            if (term.annotation.empty()) continue;
            for (const auto &out : term.outputs) {
                if (out == output) return term.annotation;
            }
        }
        return std::nullopt;
    };
    if (englishAndEngineeringEnabled_) {
        if (auto u = findIn(userTerms_)) return u;
        if (auto system = findIn(systemTerms_)) return system;
    }
    return findIn(managedTerms_);
}

std::string EngineeringLexicon::exportUserTermsJson() const {
    JsonArray arr;
    for (const auto &term : userTerms_) {
        JsonArray aliases;
        for (const auto &a : term.aliases) aliases.push_back(JsonValue{a});
        JsonArray outputs;
        for (const auto &o : term.outputs) outputs.push_back(JsonValue{o});
        JsonObject obj;
        obj["id"] = JsonValue{term.id};
        obj["category"] = JsonValue{term.category};
        obj["aliases"] = JsonValue{std::move(aliases)};
        obj["outputs"] = JsonValue{std::move(outputs)};
        obj["annotation"] = JsonValue{term.annotation};
        JsonValue item;
        item.data = std::move(obj);
        arr.push_back(std::move(item));
    }
    JsonObject root;
    root["version"] = JsonValue{int64_t{1}};
    root["terms"] = JsonValue{std::move(arr)};
    return dumpJson(JsonValue{std::move(root)});
}

ASCIIComposition::ASCIIComposition(const std::string &raw,
                                   const EngineeringLexicon &lexicon,
                                   std::optional<size_t> cursor,
                                   size_t selectedIndex) {
    if (isAllowedAsciiOrDegree(raw)) {
        size_t end = 0, count = 0;
        while (end < raw.size() && count < MAX_ASCII_COMP_LEN) {
            ++end;
            while (end < raw.size() && (static_cast<unsigned char>(raw[end]) & 0xC0) == 0x80) ++end;
            ++count;
        }
        raw_ = raw.substr(0, end);
    }
    cursor_ = cursor ? std::min(*cursor, raw_.size()) : raw_.size();
    while (cursor_ > 0 && cursor_ < raw_.size() &&
           (static_cast<unsigned char>(raw_[cursor_]) & 0xC0) == 0x80) --cursor_;
    selectedIndex_ = selectedIndex;
    rebuildCandidates(lexicon);
}

void ASCIIComposition::rebuildCandidates(const EngineeringLexicon &lexicon) {
    candidates_.clear();
    if (raw_.empty()) {
        selectedIndex_ = 0;
        return;
    }
    candidates_.push_back(raw_);
    if (cursor_ == raw_.size()) {
        const auto variants = lexicon.singleLetterVariants(raw_);
        const auto choices = variants ? *variants : lexicon.completions(raw_);
        for (const auto &c : choices) {
            if (std::find(candidates_.begin(), candidates_.end(), c) == candidates_.end()) {
                candidates_.push_back(c);
            }
        }
    }
    if (selectedIndex_ >= candidates_.size()) {
        selectedIndex_ = 0;
    }
}

const std::string &ASCIIComposition::display() const {
    if (!candidates_.empty() && selectedIndex_ < candidates_.size()) {
        return candidates_[selectedIndex_];
    }
    return raw_;
}

bool ASCIIComposition::insert(const std::string &literal, const EngineeringLexicon &lexicon) {
    if (!isAllowedAsciiOrDegree(literal)) return false;
    return insertLayerSymbols(literal, lexicon);
}

bool ASCIIComposition::insertLayerSymbols(const std::string &literal, const EngineeringLexicon &lexicon) {
    const auto baseCount = printableScalarCount(raw_);
    const auto addedCount = printableScalarCount(literal);
    if (literal.empty() || !baseCount || !addedCount ||
        *baseCount + *addedCount > MAX_ASCII_COMP_LEN) return false;
    raw_.insert(cursor_, literal);
    cursor_ += literal.size();
    selectedIndex_ = 0;
    rebuildCandidates(lexicon);
    return true;
}

bool ASCIIComposition::backspace(const EngineeringLexicon &lexicon) {
    if (cursor_ == 0) {
        return false;
    }
    // If selected candidate differs from raw, revert to raw on edit first
    size_t previous = cursor_ - 1;
    while (previous > 0 && (static_cast<unsigned char>(raw_[previous]) & 0xC0) == 0x80) --previous;
    raw_.erase(previous, cursor_ - previous);
    cursor_ = previous;
    selectedIndex_ = 0;
    rebuildCandidates(lexicon);
    return true;
}

bool ASCIIComposition::cycle(int direction, const EngineeringLexicon &lexicon) {
    if (candidates_.size() <= 1) {
        return false;
    }
    const size_t n = candidates_.size();
    if (direction < 0) {
        selectedIndex_ = (selectedIndex_ + n - 1) % n;
    } else {
        selectedIndex_ = (selectedIndex_ + 1) % n;
    }
    (void)lexicon;
    return true;
}

bool ASCIIComposition::select(size_t index, const EngineeringLexicon &lexicon) {
    if (index >= candidates_.size()) {
        return false;
    }
    selectedIndex_ = index;
    (void)lexicon;
    return true;
}

void ASCIIComposition::clear() {
    raw_.clear();
    cursor_ = 0;
    selectedIndex_ = 0;
    candidates_.clear();
}

} // namespace chewing_kanata
