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

int main() {
    testChemicalPrefixProtection();
    testEngineeringTermsJsonAndCompletions();
    testASCIIComposition();
    std::cout << "All 3 Fcitx5 engineering lexicon test suites passed." << std::endl;
    return 0;
}
