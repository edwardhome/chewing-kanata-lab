// SPDX-License-Identifier: MIT
#include "fcitx5_engineering_lexicon.h"
#include <algorithm>
#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
#include <set>
#include <sstream>
using namespace chewing_kanata;
int main(int argc, char **argv) {
    assert(argc == 2);
    std::ifstream file(argv[1]);
    const std::string data((std::istreambuf_iterator<char>(file)), {});
    CommonEnglishLexicon lexicon;
    assert(lexicon.loadFromTsv(data) && lexicon.size() == 50000);
    std::vector<std::pair<std::string, unsigned>> entries;
    std::istringstream stream(data);
    std::string word; unsigned rank;
    while (stream >> word >> rank) entries.push_back({word, rank});
    assert(entries.size() == 50000);
    std::set<std::string> prefixes;
    for (char a = 'a'; a <= 'z'; ++a) for (char b = 'a'; b <= 'z'; ++b) prefixes.insert(std::string{a, b});
    // Includes corpus head/tail as well as all widest ranges and long ranges.
    for (size_t i = 0; i < entries.size(); i += 97) {
        for (size_t n = 3; n <= std::min<size_t>(7, entries[i].first.size()); ++n) prefixes.insert(entries[i].first.substr(0, n));
    }
    for (auto i : {size_t{0}, entries.size() - 1}) for (size_t n = 2; n < entries[i].first.size(); ++n) prefixes.insert(entries[i].first.substr(0, n));
    for (const auto &prefix : prefixes) {
        std::vector<std::pair<std::string, unsigned>> matches;
        for (const auto &entry : entries) if (entry.first.size() > prefix.size() && entry.first.compare(0, prefix.size(), prefix) == 0) matches.push_back(entry);
        std::sort(matches.begin(), matches.end(), [](const auto &a, const auto &b) { return a.second < b.second; });
        std::vector<std::string> expected;
        for (size_t i = 0; i < std::min<size_t>(16, matches.size()); ++i) expected.push_back(matches[i].first);
        assert(lexicon.completions(prefix) == expected);
    }
    std::cout << "PASS: full corpus and " << prefixes.size() << " prefix full-scan oracles\n";
    assert((lexicon.completions("proj", 3) == std::vector<std::string>{"project", "projects", "projected"}));
    assert((lexicon.completions("Proj", 3) == std::vector<std::string>{"Project", "Projects", "Projected"}));
    assert((lexicon.completions("PROJ", 3) == std::vector<std::string>{"PROJECT", "PROJECTS", "PROJECTED"}));
    auto hell = lexicon.completions("hell");
    assert(std::find(hell.begin(), hell.end(), "hello") != hell.end());
    for (const auto &p : {"a", "", "prOJ", "iOS", "H2O", "co2", "C++", "foo_bar", "hello world", "https://", "中文"}) assert(lexicon.completions(p).empty());
    assert(lexicon.completions(std::string(33, 'z')).empty());
    assert(lexicon.completions("proj", 0).empty());
    std::cout << "PASS: case, raw prefix, strict extension, mixed/numeric exclusion\n";
    EngineeringLexicon engineering;
    assert(engineering.loadCommonEnglish(argv[1]));
    auto before = engineering.completions("Proj");
    assert(before.size() <= 8);
    assert(engineering.loadFromJson(R"({"version":1,"terms":[{"id":"user1","aliases":["proj"],"outputs":["Project","PrivateProject"],"annotation":"test"}]})", true));
    auto after = engineering.completions("Proj");
    assert(after[0] == "Project" && after[1] == "PrivateProject");
    assert(std::count(after.begin(), after.end(), "Project") == 1 && after.size() <= 8);
    ASCIIComposition comp("Proj", engineering);
    assert(comp.display() == "Proj" && comp.candidates()[0] == "Proj" && comp.candidates().size() <= 9);
    assert(comp.cycle(1, engineering) && comp.display() == "Project");
    assert(comp.insert("x", engineering) && comp.display() == "Projx");
    comp.clear(); assert(comp.empty());
    engineering.clearCommonEnglish(); assert(engineering.commonEnglishCount() == 0);
    assert(engineering.completions("Hell").empty());
    std::cout << "PASS: original first, explicit selection, edit resets, user priority, dedupe, eight-slot cap\n";
    const auto lineEnd = data.find('\n');
    for (const auto &bad : {data.substr(lineEnd + 1), data + data.substr(0, lineEnd + 1), data.substr(0, data.size() - 1), std::string("invalid\t0\n"), std::string(2 * 1024 * 1024 + 1, 'a')}) {
        assert(lexicon.loadFromTsv(data));
        assert(!lexicon.loadFromTsv(bad));
        assert(lexicon.size() == 0 && lexicon.completions("proj").empty());
    }
    std::string bad = data; bad[0] = 'A'; assert(!lexicon.loadFromTsv(bad));
    bad = data; auto tab = bad.find('\t'); auto end = bad.find('\n'); bad.replace(tab + 1, end - tab - 1, "50000"); assert(!lexicon.loadFromTsv(bad));
    assert(lexicon.loadFromTsv(data)); assert(!lexicon.loadFromFile("/nonexistent/common-english.tsv")); assert(lexicon.size() == 0);
    const auto lastStart = data.rfind('\n', data.size() - 2) + 1;
    const auto lastTab = data.find('\t', lastStart);
    assert(lexicon.loadFromTsv(data.substr(0, lastStart) + std::string(32, 'z') + data.substr(lastTab)));
    assert(!lexicon.loadFromTsv(data.substr(0, lastStart) + std::string(33, 'z') + data.substr(lastTab)));
    std::cout << "PASS: malformed/missing/truncated/oversize/invalid-rank/case/length fail closed without partial loading\n";
    std::cout << "PASS: 4 common English contract groups\n";
}
