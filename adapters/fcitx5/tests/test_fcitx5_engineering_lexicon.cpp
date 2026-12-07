// SPDX-License-Identifier: MIT
#include "fcitx5_engineering_lexicon.h"

#include <cassert>
#include <iostream>

using namespace chewing_kanata;

static void testEngineeringTermsJsonAndCompletions() {
    EngineeringLexicon lex;
    assert(lex.systemTermCount() >= 5);
    auto c1 = lex.completions("i2");
    assert(!c1.empty() && c1[0] == "I²C");
    assert(lex.annotationFor("I²C") == "內部整合電路匯流排");

    // User term overrides/precedes system term
    const std::string userJson = R"({
        "version": 1,
        "terms": [
            {"id": "u.1", "category": "custom", "aliases": ["axidma"], "outputs": ["AXI-DMA"], "annotation": "Direct Memory Access"}
        ]
    })";
    assert(lex.loadFromJson(userJson, true));
    assert(lex.userTermCount() == 1);
    auto cu = lex.completions("axi");
    assert(cu.size() == 1 && cu[0] == "AXI-DMA");
    assert(lex.annotationFor("AXI-DMA") == "Direct Memory Access");

    // Roundtrip export/import
    std::string exported = lex.exportUserTermsJson();
    lex.clearUserTerms();
    assert(lex.userTermCount() == 0);
    assert(lex.loadFromJson(exported, true));
    assert(lex.userTermCount() == 1);
    assert(!lex.loadFromJson("malformed", true));
    assert(lex.userTermCount() == 1);
    assert(!lex.loadFromJson(R"({"version":1,"terms":[{}]})", true));
    assert(lex.userTermCount() == 1);
    assert(!lex.loadFromJson(R"({"version":1.5,"terms":[]})", true));
    assert(lex.userTermCount() == 1);
    assert(lex.loadFromJson(R"({"version":1,"terms":[]})", true));
    assert(lex.userTermCount() == 0 && lex.completions("axi").empty());
}

static void testASCIIComposition() {
    EngineeringLexicon lex;
    ASCIIComposition comp("i2c", lex);
    assert(comp.display() == "i2c");
    assert(comp.candidates().size() >= 2);
    assert(comp.candidates()[1] == "I²C");

    assert(comp.cycle(1, lex));
    assert(comp.display() == "I²C");

    assert(!comp.insert("\n", lex)); // control rejected
    assert(comp.backspace(lex));
    assert(comp.raw() == "i2");
    assert(comp.display() == "i2");
}

static void testChemicalPrefixProtection() {
    EngineeringLexicon lex;
    assert(lex.loadFromJson(R"({"version":1,"terms":[
        {"id":"water","category":"materials","aliases":["h2o"],"outputs":["H₂O","H2O"]},
        {"id":"peroxide","category":"materials","aliases":["h2o2"],"outputs":["H₂O₂","H2O2"]}
    ]})"));
    // Raw text is supplied once by ASCIIComposition, never an extra completion.
    assert((lex.completions("H2O") == std::vector<std::string>{"H₂O"}));
    assert((lex.completions("H2O2") == std::vector<std::string>{"H₂O₂"}));
    ASCIIComposition comp("H2O", lex);
    assert(comp.display() == "H2O");
    assert(comp.cycle(1, lex));
    assert(comp.display() == "H₂O");
}


static void testLayerUnicodeEditing() {
    EngineeringLexicon lex;
    ASCIIComposition comp("Hi", lex);
    assert(comp.insertLayerSymbols("λ°中", lex));
    assert(comp.raw() == "Hiλ°中");
    assert(comp.backspace(lex) && comp.raw() == "Hiλ°");
    assert(comp.backspace(lex) && comp.raw() == "Hiλ");
    assert(comp.insert("x", lex) && comp.raw() == "Hiλx");
    const auto before = comp.raw();
    for (const auto &bad : {std::string("\n"), std::string("\xC0\xAF"), std::string("\xED\xA0\x80"),
                            std::string("\xF4\x90\x80\x80"), std::string("\xE2\x82"), std::string("\xC2\x85")}) {
        assert(!comp.insertLayerSymbols(bad, lex));
        assert(comp.raw() == before);
    }
    ASCIIComposition boundary(std::string(255, 'a'), lex);
    assert(boundary.insertLayerSymbols("°", lex));
    assert(!boundary.insertLayerSymbols("x", lex));
    assert(boundary.backspace(lex) && boundary.raw() == std::string(255, 'a'));
    std::string degrees;
    for (int i = 0; i < 257; ++i) degrees += "°";
    ASCIIComposition truncated(degrees, lex);
    assert(truncated.raw().size() == 512);
    assert(truncated.backspace(lex) && truncated.raw().size() == 510);
}

int main() {
    testLayerUnicodeEditing();
    testChemicalPrefixProtection();
    testEngineeringTermsJsonAndCompletions();
    testASCIIComposition();
    std::cout << "All 4 Fcitx5 engineering lexicon test suites passed." << std::endl;
    return 0;
}
