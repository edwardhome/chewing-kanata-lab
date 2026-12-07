// SPDX-License-Identifier: MIT
#include "fcitx5_engineering_lexicon.h"
#include "fcitx5_json.h"
#include <algorithm>
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using namespace chewing_kanata;
namespace fs = std::filesystem;
static int count = 0;
static void pass(const std::string &name) { std::cout << "PASS " << ++count << " " << name << std::endl; }
static JsonValue document() {
    JsonObject letters;
    for (char c='a';c<='z';++c) {
        letters[std::string(1,c)] = JsonValue{JsonArray{
            JsonValue{std::string(1,c)}, JsonValue{std::string(1,c-'a'+'A')}, JsonValue{std::string("λ")}}};
    }
    return JsonValue{JsonObject{{"version",JsonValue{int64_t(1)}},
        {"enabled",JsonValue{true}},{"letters",JsonValue{letters}}}};
}
static JsonObject &object(JsonValue &value) { return std::get<JsonObject>(value.data); }
static JsonArray &row(JsonValue &value, const std::string &letter = "a") {
    return std::get<JsonArray>(object(object(value)["letters"])[letter].data);
}
static void write(const fs::path &path, const std::string &text) { std::ofstream out(path); out << text; }
int main(int argc, char **argv) {
    assert(argc==2);
    fs::path root = fs::absolute(argv[1]);
    assert(!fs::exists(root));
    fs::create_directories(root);
    EngineeringLexicon lex;
    const auto valid = document();
    assert(lex.loadLetterVariantsFromJson(dumpJson(valid)));
    for (char base='a';base<='z';++base) {
        for (char value : {base,static_cast<char>(base-'a'+'A')}) {
            ASCIIComposition comp(std::string(1,value),lex);
            const char other = value==base ? static_cast<char>(base-'a'+'A') : base;
            assert((comp.candidates()==std::vector<std::string>{std::string(1,value),std::string(1,other),"λ"}));
            assert(comp.display()==std::string(1,value));
            assert(comp.cycle(1,lex) && comp.display()==std::string(1,other));
            assert(comp.cycle(1,lex) && comp.display()=="λ");
            pass("raw-first ordered table for ASCII " + std::string(1,value));
        }
    }
    {
        auto doc=valid;
        row(doc)={JsonValue{std::string("α")},JsonValue{std::string("A")},JsonValue{std::string("Å")},JsonValue{std::string("a")}};
        assert(lex.loadLetterVariantsFromJson(dumpJson(doc)));
        ASCIIComposition comp("A",lex);
        assert((comp.candidates()==std::vector<std::string>{"A","α","Å","a"}));
        assert(comp.select(2,lex) && comp.display()=="Å");
        assert(comp.insert("b",lex) && comp.raw()=="Ab" && comp.display()=="Ab");
        assert(std::find(comp.candidates().begin(),comp.candidates().end(),"Å")==comp.candidates().end());
        assert(comp.backspace(lex) && comp.raw()=="A");
        assert((comp.candidates()==std::vector<std::string>{"A","α","Å","a"}));
        assert(comp.cycle(-1,lex) && comp.display()=="a");
        assert(comp.insertLayerSymbols("@",lex) && comp.raw()=="A@" && comp.display()=="A@");
        comp.clear(); assert(comp.empty() && comp.candidates().empty());
        pass("editing and F symbol insertion use original text, not selected alternative");
    }
    {
        auto doc=valid; row(doc).clear();
        for (int i=0;i<64;++i) row(doc).push_back(JsonValue{std::to_string(i)});
        assert(lex.loadLetterVariantsFromJson(dumpJson(doc)));
        ASCIIComposition comp("A",lex);
        assert(comp.candidates().size()==65 && comp.candidates().back()=="63");
        for (int i=0;i<64;++i) assert(comp.cycle(1,lex));
        assert(comp.display()=="63" && comp.cycle(1,lex) && comp.display()=="A");
        pass("64 configured alternatives are retained beyond legacy eight-result limit");
        row(doc).push_back(JsonValue{std::string("64")});
        assert(!lex.loadLetterVariantsFromJson(dumpJson(doc)));
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A"}));
        pass("65 configured alternatives rejected without stale table");
    }
    const std::vector<std::string> invalid{
        "", " ", "a b", "\n", "\t", "\xC0\xAF", "\xED\xA0\x80", "\xF4\x90\x80\x80",
        "\xE2\x82", u8"\u0085", u8"\u00A0", u8"\u1680", u8"\u2000", u8"\u200B",
        u8"\u200D", u8"\u2028", u8"\u202E", u8"\u202F", u8"\u205F", u8"\u2060",
        u8"\u2069", u8"\u3000", u8"\u00AD", u8"\u061C", u8"\uFEFF", "abcdefghi"};
    for (size_t i=0;i<invalid.size();++i) {
        auto doc=valid; row(doc)={JsonValue{invalid[i]}};
        assert(lex.loadLetterVariantsFromJson(dumpJson(valid)));
        assert(!lex.loadLetterVariantsFromJson(dumpJson(doc)));
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A"}));
        pass("invalid Unicode/space/length alternative " + std::to_string(i+1));
    }
    {
        auto doc=valid;
        std::string maximum;for(int i=0;i<8;++i)maximum+="\xF0\xA0\x80\x80";
        row(doc)={JsonValue{maximum},JsonValue{std::string(u8"A\u030A")}};
        assert(lex.loadLetterVariantsFromJson(dumpJson(doc)));
        assert(ASCIIComposition("A",lex).candidates().size()==3);
        pass("eight Unicode scalars and 32-byte limit accept complete multibyte values");
    }
    for (int scenario=0;scenario<10;++scenario) {
        auto doc=valid;
        switch(scenario) {
        case 0: object(doc)["version"]=JsonValue{1.5};break;
        case 1: object(doc)["version"]=JsonValue{int64_t(2)};break;
        case 2: object(doc)["enabled"]=JsonValue{int64_t(1)};break;
        case 3: object(doc)["extra"]=JsonValue{true};break;
        case 4: object(object(doc)["letters"]).erase("z");break;
        case 5: object(object(doc)["letters"])["zz"]=JsonValue{JsonArray{}};break;
        case 6: object(object(doc)["letters"])["A"]=object(object(doc)["letters"])["a"];
                object(object(doc)["letters"]).erase("a");break;
        case 7: row(doc)={JsonValue{std::string("α")},JsonValue{std::string("α")}};break;
        case 8: row(doc)={JsonValue{true}};break;
        case 9: object(object(doc)["letters"])["a"]=JsonValue{std::string("a")};break;
        }
        assert(!lex.loadLetterVariantsFromJson(dumpJson(doc)));
        pass("strict document schema rejects invalid case " + std::to_string(scenario+1));
    }
    {
        auto doc=valid; object(doc)["enabled"]=JsonValue{false};
        assert(lex.loadLetterVariantsFromJson(dumpJson(doc)));
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A"}));
        assert(lex.loadLetterVariantsFromJson(dumpJson(valid)));
        lex.resetEnglishAndEngineering(false);
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A"}));
        lex.resetEnglishAndEngineering(true);
        auto empty=valid;row(empty).clear();
        assert(lex.loadLetterVariantsFromJson(dumpJson(empty)));
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A"}));
        assert(!lex.singleLetterVariants("ab") && !lex.singleLetterVariants("1") && !lex.singleLetterVariants("α"));
        pass("per-feature and global disable or empty row preserve only original letter");
    }
    {
        auto typedVersion=dumpJson(valid);
        const auto versionPosition=typedVersion.find("\"version\":1");
        assert(versionPosition!=std::string::npos);
        typedVersion.replace(versionPosition,11,"\"version\":1.0");
        assert(!lex.loadLetterVariantsFromJson(typedVersion));
        const auto old=parseJson(R"({"a":1,"a":2})");
        assert(old && old->get("a")->asInt()==2);
        assert(!parseJson(R"({"a":1,"a":2})",65536,true));
        assert(!parseJson(R"({"a":{"b":1,"b":2}})",65536,true));
        auto duplicate=dumpJson(valid); duplicate.insert(1,"\"enabled\":true,");
        assert(!lex.loadLetterVariantsFromJson(duplicate));
        assert(!lex.loadLetterVariantsFromJson(std::string(65537,' ')));
        pass("strict duplicate-key parsing is opt-in and bounded");
    }
    {
        const auto defaults=root/"defaults.json", user=root/"user.json";
        write(defaults,dumpJson(valid));
        assert(lex.loadLetterVariants(defaults.string(),user.string()));
        assert(ASCIIComposition("A",lex).candidates().size()==3);
        pass("absent user file loads packaged table");
        auto custom=valid;row(custom)={JsonValue{std::string("Å")}};
        write(user,dumpJson(custom));
        assert(lex.loadLetterVariants(defaults.string(),user.string()));
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A","Å"}));
        pass("complete user table takes precedence");
        write(user,"invalid");
        assert(!lex.loadLetterVariants(defaults.string(),user.string()));
        assert((ASCIIComposition("A",lex).candidates()==std::vector<std::string>{"A"}));
        std::ifstream unchanged(user);std::string value;unchanged>>value;assert(value=="invalid");
        pass("invalid user file disables without fallback or file edits");
        fs::remove(user);fs::create_symlink(defaults,user);
        assert(!lex.loadLetterVariants(defaults.string(),user.string()));
        fs::remove(user);fs::create_symlink(root/"missing",user);
        assert(!lex.loadLetterVariants(defaults.string(),user.string()));
        pass("existing and dangling symlinks are not followed or replaced");
        fs::remove(user);fs::create_directory(user);
        assert(!lex.loadLetterVariants(defaults.string(),user.string()));
        fs::remove(user);fs::remove(defaults);
        assert(!lex.loadLetterVariants(defaults.string(),user.string()));
        pass("directory or missing packaged table disables only alternatives");
    }
    std::cout << "TOTAL " << count << " letter variant unit cases" << std::endl;
}
