// SPDX-License-Identifier: MIT
#include "fcitx5_engineering_lexicon.h"
#include "fcitx5_sha256.h"
#include <cassert>
#include <fstream>
#include <filesystem>
#include <iostream>
#include <iterator>
using namespace chewing_kanata;
int main(int argc,char**argv) {
    assert(argc==2); const std::filesystem::path root(argv[1]);
    assert(sha256("")=="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    assert(sha256("abc")=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    assert(sha256(std::string(1000000,'a'))=="cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
    EngineeringLexicon lexicon;
    assert(lexicon.loadManagedFromFile((root/"approved/active.json").string()));
    assert((lexicon.completions("testkey")==std::vector<std::string>{"TestOutput"}));
    assert((lexicon.completions("TESTKEY")==std::vector<std::string>{"TestOutput"}));
    assert(lexicon.completions("testk").empty());
    assert((lexicon.managedChinese("ㄘㄜˋ-ㄕˋ")==std::vector<std::string>{"測試"}));
    assert(lexicon.managedChinese("ㄕˋ").empty());
    assert(!lexicon.completions("uar").empty());
    assert(lexicon.loadFromJson(R"({"version":1,"terms":[{"id":"temporary","aliases":["tempkey"],"outputs":["TempOutput"]}]})", true));
    lexicon.resetEnglishAndEngineering(false);
    assert(lexicon.completions("uar").empty() && lexicon.completions("tempkey").empty());
    assert((lexicon.completions("testkey")==std::vector<std::string>{"TestOutput"}));
    lexicon.resetEnglishAndEngineering(true);
    assert(!lexicon.completions("uar").empty() && lexicon.completions("tempkey").empty());
    std::cout<<"PASS: approved engineering exact aliases and Chinese exact reading\n";
    assert(!lexicon.loadManagedFromFile((root/"corrupt/active.json").string()));
    assert((lexicon.completions("testkey")==std::vector<std::string>{"TestOutput"}));
    EngineeringLexicon fresh;
    assert(!fresh.loadManagedFromFile((root/"corrupt/active.json").string()));
    assert(fresh.completions("testkey").empty());
    assert(!fresh.loadManagedFromFile((root/"foreign/active.json").string()));
    assert(!fresh.loadManagedFromFile((root/"mismatch/active.json").string()));
    assert(!fresh.loadManagedFromFile((root/"bad-id/active.json").string()));
    assert(!fresh.loadManagedFromFile((root/"linked/active.json").string()));
    std::cout<<"PASS: invalid reload retains last good index; new engine rejects unapproved or corrupt files\n";
    assert(lexicon.loadManagedFromFile((root/"disabled/active.json").string()));
    assert(lexicon.completions("testkey").empty()&&lexicon.managedChinese("ㄘㄜˋ-ㄕˋ").empty());
    assert(lexicon.loadManagedFromFile((root/"backup/active.json").string()));
    assert((lexicon.completions("testkey")==std::vector<std::string>{"TestOutput"}));
    std::cout<<"PASS: disable clears both indexes; checksum-valid backup recovers\n";
    std::cout<<"PASS: 3 managed runtime groups plus SHA-256 known vectors\n";
}
