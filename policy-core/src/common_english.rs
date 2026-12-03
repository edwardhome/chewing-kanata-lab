// SPDX-License-Identifier: MIT
//! Offline general-English completion, separate from technical/native lanes.
//! Bundled data attribution and provenance: resources/common-english/.
use std::sync::OnceLock;

const WORDS: &str = include_str!("../resources/common-english/words.tsv");
const COUNT: usize = 50_000;
const TOP: usize = 16;
const EMPTY: u16 = u16::MAX;

#[derive(Debug)]
struct Entry {
    word: &'static str,
    rank: u16,
}

#[derive(Debug)]
pub struct CommonEnglishLexicon {
    entries: Vec<Entry>,
    // Two-letter prefixes are the widest ranges. Build their bounded top list
    // once; ordinary keystrokes never scan the full 50,000-word dictionary.
    short: Vec<[u16; TOP]>,
}

impl CommonEnglishLexicon {
    pub fn bundled() -> &'static Self {
        static BUNDLED: OnceLock<CommonEnglishLexicon> = OnceLock::new();
        BUNDLED.get_or_init(|| Self::parse(WORDS).unwrap_or_else(|| Self {
            entries: Vec::new(), short: vec![[EMPTY; TOP]; 26 * 26],
        }))
    }

    fn parse(data: &'static str) -> Option<Self> {
        let mut entries: Vec<Entry> = Vec::with_capacity(COUNT);
        let mut ranks = vec![false; COUNT];
        for line in data.lines() {
            let (word, number) = line.split_once('\t')?;
            let rank: u16 = number.parse().ok()?;
            if entries.len() >= COUNT || !(2..=32).contains(&word.len())
                || !word.bytes().all(|b| b.is_ascii_lowercase())
                || usize::from(rank) >= COUNT || ranks[usize::from(rank)]
                || entries.last().is_some_and(|e| e.word >= word) {
                return None;
            }
            ranks[usize::from(rank)] = true;
            entries.push(Entry { word, rank });
        }
        if entries.len() != COUNT { return None; }
        let mut short = vec![[EMPTY; TOP]; 26 * 26];
        for (index, entry) in entries.iter().enumerate() {
            if entry.word.len() > 2 {
                Self::insert(&entries, &mut short[Self::bucket(entry.word)], index as u16);
            }
        }
        Some(Self { entries, short })
    }

    fn bucket(prefix: &str) -> usize {
        usize::from(prefix.as_bytes()[0] - b'a') * 26 + usize::from(prefix.as_bytes()[1] - b'a')
    }

    fn insert(entries: &[Entry], top: &mut [u16; TOP], index: u16) {
        let rank = entries[usize::from(index)].rank;
        if let Some(position) = top.iter().position(|&i| i == EMPTY || rank < entries[usize::from(i)].rank) {
            top.copy_within(position..TOP - 1, position + 1);
            top[position] = index;
        }
    }

    /// Strictly longer completions only. Keep the user's exact typed prefix,
    /// including casing, and never transform mixed-case identifiers or symbols.
    pub fn completions(&self, prefix: &str, limit: usize) -> Vec<String> {
        if limit == 0 || !(2..=32).contains(&prefix.len())
            || !prefix.bytes().all(|b| b.is_ascii_alphabetic()) {
            return Vec::new();
        }
        let upper = prefix.bytes().all(|b| b.is_ascii_uppercase());
        let lower_case = prefix.bytes().all(|b| b.is_ascii_lowercase());
        let title = prefix.as_bytes()[0].is_ascii_uppercase()
            && prefix.as_bytes()[1..].iter().all(|b| b.is_ascii_lowercase());
        if !(upper || lower_case || title) { return Vec::new(); }
        let lower = prefix.to_ascii_lowercase();
        let indices = if lower.len() == 2 {
            self.short[Self::bucket(&lower)]
        } else {
            let start = self.entries.partition_point(|entry| entry.word < lower.as_str());
            let mut top = [EMPTY; TOP];
            for (offset, entry) in self.entries[start..].iter().enumerate() {
                if !entry.word.starts_with(&lower) { break; }
                if entry.word.len() > lower.len() {
                    Self::insert(&self.entries, &mut top, (start + offset) as u16);
                }
            }
            top
        };
        indices.into_iter().take_while(|&i| i != EMPTY).take(limit.min(TOP))
            .map(|i| {
                let word = self.entries[usize::from(i)].word;
                let suffix = &word[prefix.len()..];
                let mut result = String::with_capacity(word.len());
                result.push_str(prefix);
                if upper { result.push_str(&suffix.to_ascii_uppercase()); }
                else { result.push_str(suffix); }
                result
            }).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use sha2::{Digest, Sha256};

    #[test]
    fn real_corpus_has_exact_count_valid_ranks_and_manifest_digest() {
        let lexicon = CommonEnglishLexicon::parse(WORDS).expect("valid bundled list");
        assert_eq!(lexicon.entries.len(), COUNT);
        let manifest: serde_json::Value = serde_json::from_str(include_str!("../resources/common-english/manifest.json")).unwrap();
        assert_eq!(manifest["count"], COUNT);
        assert_eq!(manifest["data_sha256"], format!("{:x}", Sha256::digest(WORDS.as_bytes())));
    }

    #[test]
    fn all_short_prefixes_and_sampled_long_prefixes_match_full_scan_oracle() {
        let lexicon = CommonEnglishLexicon::bundled();
        let mut prefixes = std::collections::BTreeSet::new();
        for first in b'a'..=b'z' { for second in b'a'..=b'z' {
            prefixes.insert(String::from_utf8(vec![first, second]).unwrap());
        }}
        for entry in lexicon.entries.iter().step_by(97) {
            for length in 3..=entry.word.len().min(7) {
                prefixes.insert(entry.word[..length].to_string());
            }
        }
        for prefix in prefixes {
            let mut expected: Vec<_> = lexicon.entries.iter()
                .filter(|e| e.word.starts_with(&prefix) && e.word.len() > prefix.len()).collect();
            expected.sort_by_key(|e| e.rank);
            let expected: Vec<_> = expected.into_iter().take(TOP).map(|e| e.word.to_string()).collect();
            assert_eq!(lexicon.completions(&prefix, TOP), expected, "{prefix}");
        }
    }

    #[test]
    fn frequency_ranking_case_and_raw_prefix_are_preserved() {
        let lexicon = CommonEnglishLexicon::bundled();
        assert_eq!(lexicon.completions("proj", 3), ["project", "projects", "projected"]);
        assert_eq!(lexicon.completions("Proj", 3), ["Project", "Projects", "Projected"]);
        assert_eq!(lexicon.completions("PROJ", 3), ["PROJECT", "PROJECTS", "PROJECTED"]);
        for prefix in ["prOJ", "iOS", "co2", "H2O", "C++", "foo bar", "你好", "a", "", "naïve", "https://", "a@b", "foo_bar"] {
            assert!(lexicon.completions(prefix, TOP).is_empty(), "{prefix}");
        }
        assert!(lexicon.completions(&"x".repeat(33), TOP).is_empty());
        assert!(lexicon.completions("proj", 0).is_empty());
        assert!(lexicon.completions("in", TOP).iter().all(|w| w.starts_with("in") && w != "in"));
    }

    #[test]
    fn parser_accepts_32_letters_and_rejects_33_without_partial_loading() {
        let (last_word, rank) = WORDS.lines().last().unwrap().split_once('\t').unwrap();
        let last_start = WORDS.len() - last_word.len() - rank.len() - 2;
        for length in [32, 33] {
            let data = format!("{}{}\t{}\n", &WORDS[..last_start], "z".repeat(length), rank);
            let parsed = CommonEnglishLexicon::parse(Box::leak(data.into_boxed_str()));
            assert_eq!(parsed.is_some(), length == 32);
        }
    }
}
