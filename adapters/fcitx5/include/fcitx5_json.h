// SPDX-License-Identifier: MIT
#ifndef FCITX5_JSON_H
#define FCITX5_JSON_H

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <variant>
#include <vector>

namespace chewing_kanata {

struct JsonValue;
using JsonArray = std::vector<JsonValue>;
using JsonObject = std::map<std::string, JsonValue>;

struct JsonValue {
    using Storage = std::variant<std::nullptr_t, bool, int64_t, double, std::string, JsonArray, JsonObject>;
    Storage data{nullptr};

    bool isNull() const { return std::holds_alternative<std::nullptr_t>(data); }
    bool isBool() const { return std::holds_alternative<bool>(data); }
    bool isInt() const { return std::holds_alternative<int64_t>(data); }
    bool isNumber() const { return isInt() || std::holds_alternative<double>(data); }
    bool isString() const { return std::holds_alternative<std::string>(data); }
    bool isArray() const { return std::holds_alternative<JsonArray>(data); }
    bool isObject() const { return std::holds_alternative<JsonObject>(data); }

    const std::string *asString() const { return std::get_if<std::string>(&data); }
    const JsonArray *asArray() const { return std::get_if<JsonArray>(&data); }
    const JsonObject *asObject() const { return std::get_if<JsonObject>(&data); }
    std::optional<bool> asBool() const {
        if (auto *p = std::get_if<bool>(&data)) return *p;
        return std::nullopt;
    }
    std::optional<int64_t> asInt() const {
        if (auto *p = std::get_if<int64_t>(&data)) return *p;
        if (auto *p = std::get_if<double>(&data)) return static_cast<int64_t>(*p);
        return std::nullopt;
    }

    const JsonValue *get(const std::string &key) const {
        auto *obj = asObject();
        if (!obj) return nullptr;
        auto it = obj->find(key);
        return it == obj->end() ? nullptr : &it->second;
    }
};

std::optional<JsonValue> parseJson(const std::string &input, size_t maxBytes = 2 * 1024 * 1024,
                                   bool rejectDuplicateKeys = false);
std::string dumpJson(const JsonValue &val);

} // namespace chewing_kanata

#endif // FCITX5_JSON_H
