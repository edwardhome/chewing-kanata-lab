// SPDX-License-Identifier: MIT
#include "fcitx5_engineering_lexicon.h"
#include "fcitx5_json.h"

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

std::vector<EngineeringTerm> parseTermsDocument(const std::string &jsonStr) {
    auto root = parseJson(jsonStr, 2 * 1024 * 1024);
    if (!root || !root->isObject()) return {};
    const auto *ver = root->get("version");
    const auto *terms = root->get("terms");
    if (!ver || !terms || ver->asInt() != 1 || !terms->isArray()) return {};

    std::vector<EngineeringTerm> out;
    for (const auto &item : *terms->asArray()) {
        if (!item.isObject()) continue;
        EngineeringTerm term;
        if (auto *id = item.get("id"); id && id->isString()) term.id = *id->asString();
        if (auto *cat = item.get("category"); cat && cat->isString()) term.category = *cat->asString();
        if (auto *ann = item.get("annotation"); ann && ann->isString()) term.annotation = *ann->asString();
        if (auto *aliases = item.get("aliases"); aliases && aliases->isArray()) {
            for (const auto &a : *aliases->asArray()) {
                if (a.isString() && !a.asString()->empty()) {
                    term.aliases.push_back(*a.asString());
                }
            }
        }
        if (auto *outputs = item.get("outputs"); outputs && outputs->isArray()) {
            for (const auto &o : *outputs->asArray()) {
                if (o.isString() && !o.asString()->empty()) {
                    term.outputs.push_back(*o.asString());
                }
            }
        }
        if (!term.aliases.empty() && !term.outputs.empty()) {
            out.push_back(std::move(term));
        }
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
    if (parsed.empty()) {
        return false;
    }
    if (isUser) {
        userTerms_ = std::move(parsed);
    } else {
        systemTerms_ = std::move(parsed);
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

void EngineeringLexicon::clearUserTerms() {
    userTerms_.clear();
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
                if (matches(alias)) {
                    matched = true;
                    break;
                }
            }
            if (!matched) {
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
    collect(userTerms_);
    if (results.size() < maxResults) {
        collect(systemTerms_);
    }
    // General English fills only unused slots; technical/user order is unchanged.
    if (results.size() < maxResults) {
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
    if (auto u = findIn(userTerms_)) return u;
    return findIn(systemTerms_);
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
        raw_ = raw.substr(0, MAX_ASCII_COMP_LEN);
    }
    cursor_ = cursor ? std::min(*cursor, raw_.size()) : raw_.size();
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
        for (const auto &c : lexicon.completions(raw_)) {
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
    if (literal.empty() || !isAllowedAsciiOrDegree(literal) ||
        raw_.size() + literal.size() > MAX_ASCII_COMP_LEN) {
        return false;
    }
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
    raw_.erase(cursor_ - 1, 1);
    --cursor_;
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
