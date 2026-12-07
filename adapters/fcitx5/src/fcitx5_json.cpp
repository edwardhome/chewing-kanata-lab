// SPDX-License-Identifier: MIT
#include "fcitx5_json.h"

#include <cctype>
#include <cstdlib>
#include <sstream>

namespace chewing_kanata {

namespace {

constexpr int MAX_DEPTH = 32;

void appendUtf8(std::string &out, uint32_t cp) {
    if (cp <= 0x7F) {
        out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FF) {
        out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
        out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0x10FFFF) {
        out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
}

class Parser {
public:
    explicit Parser(const std::string &src, bool rejectDuplicateKeys)
        : s_(src), rejectDuplicateKeys_(rejectDuplicateKeys) {}

    std::optional<JsonValue> parseRoot() {
        skipWs();
        auto v = parseValue(0);
        if (!v) return std::nullopt;
        skipWs();
        if (pos_ != s_.size()) return std::nullopt;
        return v;
    }

private:
    const std::string &s_;
    size_t pos_ = 0;
    const bool rejectDuplicateKeys_;

    void skipWs() {
        while (pos_ < s_.size() &&
               (s_[pos_] == ' ' || s_[pos_] == '\t' || s_[pos_] == '\n' || s_[pos_] == '\r')) {
            ++pos_;
        }
    }

    bool consume(char c) {
        skipWs();
        if (pos_ < s_.size() && s_[pos_] == c) {
            ++pos_;
            return true;
        }
        return false;
    }

    std::optional<JsonValue> parseValue(int depth) {
        if (depth > MAX_DEPTH) return std::nullopt;
        skipWs();
        if (pos_ >= s_.size()) return std::nullopt;
        char c = s_[pos_];
        if (c == '"') {
            auto str = parseString();
            if (!str) return std::nullopt;
            return JsonValue{*str};
        }
        if (c == '{') return parseObject(depth + 1);
        if (c == '[') return parseArray(depth + 1);
        if (c == 't' && s_.compare(pos_, 4, "true") == 0) {
            pos_ += 4;
            return JsonValue{true};
        }
        if (c == 'f' && s_.compare(pos_, 5, "false") == 0) {
            pos_ += 5;
            return JsonValue{false};
        }
        if (c == 'n' && s_.compare(pos_, 4, "null") == 0) {
            pos_ += 4;
            return JsonValue{nullptr};
        }
        if (c == '-' || std::isdigit(static_cast<unsigned char>(c))) {
            return parseNumber();
        }
        return std::nullopt;
    }

    std::optional<uint32_t> parseHex4() {
        if (pos_ + 4 > s_.size()) return std::nullopt;
        uint32_t val = 0;
        for (int i = 0; i < 4; ++i) {
            char c = s_[pos_++];
            val <<= 4;
            if (c >= '0' && c <= '9') val |= (c - '0');
            else if (c >= 'a' && c <= 'f') val |= (c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') val |= (c - 'A' + 10);
            else return std::nullopt;
        }
        return val;
    }

    std::optional<std::string> parseString() {
        if (pos_ >= s_.size() || s_[pos_] != '"') return std::nullopt;
        ++pos_;
        std::string out;
        while (pos_ < s_.size()) {
            char c = s_[pos_++];
            if (c == '"') return out;
            if (static_cast<unsigned char>(c) < 0x20) return std::nullopt;
            if (c != '\\') {
                out.push_back(c);
                continue;
            }
            if (pos_ >= s_.size()) return std::nullopt;
            char esc = s_[pos_++];
            switch (esc) {
            case '"': out.push_back('"'); break;
            case '\\': out.push_back('\\'); break;
            case '/': out.push_back('/'); break;
            case 'b': out.push_back('\b'); break;
            case 'f': out.push_back('\f'); break;
            case 'n': out.push_back('\n'); break;
            case 'r': out.push_back('\r'); break;
            case 't': out.push_back('\t'); break;
            case 'u': {
                auto cp = parseHex4();
                if (!cp) return std::nullopt;
                if (*cp >= 0xD800 && *cp <= 0xDBFF) {
                    if (pos_ + 2 <= s_.size() && s_[pos_] == '\\' && s_[pos_ + 1] == 'u') {
                        pos_ += 2;
                        auto low = parseHex4();
                        if (!low || *low < 0xDC00 || *low > 0xDFFF) return std::nullopt;
                        uint32_t full = 0x10000 + (((*cp - 0xD800) << 10) | (*low - 0xDC00));
                        appendUtf8(out, full);
                    } else {
                        return std::nullopt;
                    }
                } else {
                    appendUtf8(out, *cp);
                }
                break;
            }
            default:
                return std::nullopt;
            }
        }
        return std::nullopt;
    }

    std::optional<JsonValue> parseNumber() {
        size_t start = pos_;
        if (s_[pos_] == '-') ++pos_;
        if (pos_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[pos_]))) {
            return std::nullopt;
        }
        while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
        bool isFloat = false;
        if (pos_ < s_.size() && s_[pos_] == '.') {
            isFloat = true;
            ++pos_;
            if (pos_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[pos_]))) {
                return std::nullopt;
            }
            while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
        }
        if (pos_ < s_.size() && (s_[pos_] == 'e' || s_[pos_] == 'E')) {
            isFloat = true;
            ++pos_;
            if (pos_ < s_.size() && (s_[pos_] == '+' || s_[pos_] == '-')) ++pos_;
            if (pos_ >= s_.size() || !std::isdigit(static_cast<unsigned char>(s_[pos_]))) {
                return std::nullopt;
            }
            while (pos_ < s_.size() && std::isdigit(static_cast<unsigned char>(s_[pos_]))) ++pos_;
        }
        std::string numStr = s_.substr(start, pos_ - start);
        char *endPtr = nullptr;
        if (!isFloat) {
            long long val = std::strtoll(numStr.c_str(), &endPtr, 10);
            if (endPtr == numStr.c_str() + numStr.size()) {
                return JsonValue{static_cast<int64_t>(val)};
            }
        }
        double d = std::strtod(numStr.c_str(), &endPtr);
        if (endPtr != numStr.c_str() + numStr.size()) return std::nullopt;
        return JsonValue{d};
    }

    std::optional<JsonValue> parseArray(int depth) {
        if (!consume('[')) return std::nullopt;
        JsonArray arr;
        if (consume(']')) return JsonValue{std::move(arr)};
        while (true) {
            auto val = parseValue(depth);
            if (!val) return std::nullopt;
            arr.push_back(std::move(*val));
            if (consume(']')) return JsonValue{std::move(arr)};
            if (!consume(',')) return std::nullopt;
        }
    }

    std::optional<JsonValue> parseObject(int depth) {
        if (!consume('{')) return std::nullopt;
        JsonObject obj;
        if (consume('}')) return JsonValue{std::move(obj)};
        while (true) {
            skipWs();
            auto key = parseString();
            if (!key) return std::nullopt;
            if (!consume(':')) return std::nullopt;
            auto val = parseValue(depth);
            if (!val) return std::nullopt;
            if (rejectDuplicateKeys_ && obj.count(*key)) return std::nullopt;
            obj[std::move(*key)] = std::move(*val);
            if (consume('}')) return JsonValue{std::move(obj)};
            if (!consume(',')) return std::nullopt;
        }
    }
};

void dumpString(std::ostringstream &os, const std::string &s) {
    os << '"';
    for (unsigned char c : s) {
        switch (c) {
        case '"': os << "\\\""; break;
        case '\\': os << "\\\\"; break;
        case '\b': os << "\\b"; break;
        case '\f': os << "\\f"; break;
        case '\n': os << "\\n"; break;
        case '\r': os << "\\r"; break;
        case '\t': os << "\\t"; break;
        default:
            if (c < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", c);
                os << buf;
            } else {
                os << static_cast<char>(c);
            }
            break;
        }
    }
    os << '"';
}

void dumpVal(std::ostringstream &os, const JsonValue &v) {
    if (v.isNull()) {
        os << "null";
    } else if (auto *b = std::get_if<bool>(&v.data)) {
        os << (*b ? "true" : "false");
    } else if (auto *i = std::get_if<int64_t>(&v.data)) {
        os << *i;
    } else if (auto *d = std::get_if<double>(&v.data)) {
        os << *d;
    } else if (auto *s = std::get_if<std::string>(&v.data)) {
        dumpString(os, *s);
    } else if (auto *arr = std::get_if<JsonArray>(&v.data)) {
        os << '[';
        for (size_t idx = 0; idx < arr->size(); ++idx) {
            if (idx > 0) os << ',';
            dumpVal(os, (*arr)[idx]);
        }
        os << ']';
    } else if (auto *obj = std::get_if<JsonObject>(&v.data)) {
        os << '{';
        bool first = true;
        for (const auto &[k, val] : *obj) {
            if (!first) os << ',';
            first = false;
            dumpString(os, k);
            os << ':';
            dumpVal(os, val);
        }
        os << '}';
    }
}

} // namespace

std::optional<JsonValue> parseJson(const std::string &input, size_t maxBytes,
                                   bool rejectDuplicateKeys) {
    if (input.size() > maxBytes) {
        return std::nullopt;
    }
    Parser p(input, rejectDuplicateKeys);
    return p.parseRoot();
}

std::string dumpJson(const JsonValue &val) {
    std::ostringstream os;
    dumpVal(os, val);
    return os.str();
}

} // namespace chewing_kanata
