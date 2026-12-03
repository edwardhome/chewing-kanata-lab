// SPDX-License-Identifier: MIT
//! 專業技術詞彙庫與前綴補全 (TechnicalLexicon)
//! 移植自 edwardhome/AI-Bopomofo (TechnicalLexicon.swift)

use std::collections::BTreeSet;
use crate::engineering_lexicon::{EngineeringLexicon, TechnicalCandidate};
use std::path::PathBuf;
use std::sync::Arc;
use crate::shared_lexicon::LexiconIndex;
use crate::user_engineering::{UserEngineeringTerm, UserTermsError, validate_user_terms,
    parse_user_terms, MAX_USER_TERMS_BYTES, USER_TERMS_FILENAME};

pub const BUILTIN_TERMS: &[&str] = &[
    "Apple",
    "C++",
    "Codex",
    "CoreML",
    "FPGA",
    "Flask",
    "Git",
    "GitHub",
    "InputMethodKit",
    "MacBook",
    "McBopomofo",
    "OpenOCD",
    "PySide6",
    "Python",
    "RTX",
    "STM32",
    "Swift",
    "SystemVerilog",
    "VHDL",
    "Verilog",
    "Vivado",
    "Xcode",
    "branch",
    "module",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TechnicalLexicon {
    words: Vec<String>,
    user_terms: Vec<UserEngineeringTerm>,
    shared_index: Option<Arc<LexiconIndex>>,
}

impl Default for TechnicalLexicon {
    fn default() -> Self {
        Self::new(&[])
    }
}

impl TechnicalLexicon {
    pub fn new(custom: &[String]) -> Self {
        // Prepare the shared index when the service loads its lexicon, not on
        // the user's first completion keystroke. Subsequent instances reuse it.
        let _ = crate::common_english::CommonEnglishLexicon::bundled();
        let mut set = BTreeSet::new();
        for b in BUILTIN_TERMS {
            set.insert(b.to_string());
        }
        for w in custom.iter().take(5000) {
            if Self::is_valid(w) {
                set.insert(w.clone());
            }
        }
        Self {
            words: set.into_iter().collect(),
            user_terms: vec![],
            shared_index: None,
        }
    }

    /// Install an already locally approved immutable snapshot at an idle boundary.
    pub fn with_shared_index(mut self, index: Option<Arc<LexiconIndex>>) -> Self {
        self.shared_index = index;
        self
    }

    pub fn with_user_terms(mut self, terms: Vec<UserEngineeringTerm>) -> Result<Self, UserTermsError> {
        validate_user_terms(&terms)?;
        self.user_terms = terms;
        Ok(self)
    }

    /// 驗證單字格式：
    /// 1. 非空且不以 '#' 開頭
    /// 2. UTF-8 長度 <= 128
    /// 3. 不包含空白字元
    /// 4. 允許 ASCII 字母/數字及標準工程與自然科學 Unicode 拓撲字符（上下標、希臘字元等）
    pub fn is_valid(word: &str) -> bool {
        let trimmed = word.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') || trimmed.len() > 128 {
            return false;
        }
        if trimmed != word || trimmed.chars().any(|c| c.is_whitespace() || c.is_control()
            || matches!(c, '\u{00ad}' | '\u{061c}' | '\u{200b}'..='\u{200f}' | '\u{2028}'..='\u{202e}' | '\u{2060}'..='\u{206f}' | '\u{feff}')) {
            return false;
        }
        // 不能為純 ASCII 數字
        if trimmed.chars().all(|c| c.is_ascii_digit()) {
            return false;
        }
        true
    }

    /// 解析文字內容（支援純每行一詞，或小麥注音/新酷音格式 `word _english_...`）
    pub fn parse_terms(content: &str) -> Vec<String> {
        let mut terms = Vec::new();
        for line in content.lines() {
            let line = line.trim();
            if line.is_empty() || line.starts_with('#') {
                continue;
            }
            let fields: Vec<&str> = line.split_whitespace().collect();
            if fields.is_empty() {
                continue;
            }
            let candidate = fields[0];
            if fields.len() >= 2 && fields[1].starts_with("_english_") {
                if Self::is_valid(candidate) {
                    terms.push(candidate.to_string());
                }
            } else if fields.len() == 1 {
                if Self::is_valid(candidate) {
                    terms.push(candidate.to_string());
                }
            }
            if terms.len() >= 5000 {
                break;
            }
        }
        terms
    }

    /// 取得 Windows %APPDATA%\ChewingDev\technical-terms.txt 檔案路徑
    pub fn default_user_lexicon_path() -> Option<PathBuf> {
        std::env::var_os("APPDATA").map(|appdata| {
            let mut p = PathBuf::from(appdata);
            p.push("ChewingDev");
            p.push("technical-terms.txt");
            p
        })
    }

    /// 從檔案載入自訂技術詞庫
    pub fn load_from_file_or_default() -> Self {
        let mut lexicon = Self::default();
        if let Some(path) = Self::default_user_lexicon_path() {
            if path.exists() {
                if let Ok(content) = std::fs::read_to_string(&path) {
                    let terms = Self::parse_terms(&content);
                    lexicon = Self::new(&terms);
                }
            }
            use std::io::Read;
            if let Ok(file) = std::fs::File::open(path.with_file_name(USER_TERMS_FILENAME)) {
                let mut bytes = Vec::new();
                if file.take((MAX_USER_TERMS_BYTES + 1) as u64).read_to_end(&mut bytes).is_ok() {
                    if let Ok(terms) = parse_user_terms(&bytes) { lexicon.user_terms = terms; }
                }
            }
        }
        lexicon
    }

    /// 前綴補全查詢：
    /// - 傳統詞庫前綴 >= 2；工程別名兩字元僅精確匹配，三字元起才展開
    /// - 不包含空白
    /// - 工程詞條使用已校對的 ASCII 別名，輸出 Unicode 不做相容性正規化
    /// - 排除與前綴完全一致之項目
    /// - 最多回傳 8 個結果
    pub fn completions(&self, prefix: &str) -> Vec<String> {
        self.candidate_items(prefix).into_iter().map(|c| c.text).collect()
    }

    pub fn candidate_items(&self, prefix: &str) -> Vec<TechnicalCandidate> {
        // Single letters offer only explicit alphabet case alternatives, never
        // one-letter prefix expansion into words or chemical formulas.
        if prefix.len() == 1 && prefix.bytes().all(|b| b.is_ascii_alphabetic()) {
            return EngineeringLexicon::bundled().matches(prefix).0.into_iter()
                .filter(|candidate| candidate.text != prefix).collect();
        }
        if !(2..=64).contains(&prefix.len()) || !prefix.bytes().all(|b| (33..=126).contains(&b)) {
            return vec![];
        }
        let lower = prefix.to_ascii_lowercase();
        let user_matches = |exact: bool| self.user_terms.iter().filter(move |term| {
            if exact { term.input.eq_ignore_ascii_case(prefix) }
            else { prefix.len() >= 3 && !term.input.eq_ignore_ascii_case(prefix)
                && term.input.to_ascii_lowercase().starts_with(&prefix.to_ascii_lowercase()) }
        }).map(|term| TechnicalCandidate { text: term.output.clone(),
            annotation: if term.annotation.is_empty() { None } else { Some(term.annotation.clone()) } });
        let (exact, engineering_prefix) = EngineeringLexicon::bundled().matches(prefix);
        let legacy = self.words.iter().filter(|w| w.to_ascii_lowercase().starts_with(&lower))
            .map(|w| TechnicalCandidate { text: w.clone(), annotation: None });
        let mut seen = BTreeSet::from([prefix.to_string()]);
        let shared = self.shared_index.as_ref().into_iter()
            .flat_map(|index| index.engineering(prefix)).map(|entry| TechnicalCandidate {
                text: entry.text.clone(), annotation: entry.annotation.clone(),
            });
        let mut candidates: Vec<_> = user_matches(true).chain(exact).chain(legacy).chain(user_matches(false)).chain(engineering_prefix).chain(shared)
            .filter(|c| seen.insert(c.text.clone())).take(8).collect();
        // General English fills unused slots only. Existing technical/user/shared
        // candidates keep exactly their previous order and available slots.
        if candidates.len() < 8 {
            for text in crate::common_english::CommonEnglishLexicon::bundled().completions(prefix, 16) {
                if seen.insert(text.clone()) {
                    candidates.push(TechnicalCandidate { text, annotation: None });
                    if candidates.len() == 8 { break; }
                }
            }
        }
        candidates
    }

    /// Explicit conversion lookup only: do not call from native Chinese selection.
    /// Exact whole-composition lookup, never substring or annotation matching.
    /// Original/native candidates are retained by the caller; no result is auto-selected.
    pub fn chinese_candidate_items(&self, composition: &str) -> Vec<TechnicalCandidate> {
        if composition.is_empty() || composition.encode_utf16().count() > 128 { return vec![]; }
        let user = self.user_terms.iter()
            .filter(|term| term.zh_aliases.iter().any(|alias| alias == composition))
            .map(|term| TechnicalCandidate { text: term.output.clone(),
                annotation: if term.annotation.is_empty() { None } else { Some(term.annotation.clone()) } });
        let mut seen = BTreeSet::from([composition.to_string()]);
        user.chain(EngineeringLexicon::bundled().chinese_matches(composition))
            .filter(|candidate| seen.insert(candidate.text.clone())).collect()
    }

    pub fn words(&self) -> &[String] {
        &self.words
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn custom_aliases_keep_raw_first_and_preserve_legacy_completions() {
        let terms = vec![UserEngineeringTerm { input: "x2o".into(), output: "X₂O".into(), annotation: "合成測試".into(), zh_aliases: vec![] }];
        let lexicon = TechnicalLexicon::new(&["ExampleWord".into()]).with_user_terms(terms).unwrap();
        assert_eq!(lexicon.completions("X2O"), ["X₂O"]);
        assert!(lexicon.completions("x2").is_empty());
        assert!(lexicon.completions("Exa").contains(&"ExampleWord".into()));
        let composition = crate::shift_letter::ASCIIComposition::new("X2O", None, 0, &lexicon);
        assert_eq!(composition.display(), "X2O");
        assert!(TechnicalLexicon::default().completions("X2O").is_empty());
    }

    #[test]
    fn test_builtin_terms_loaded() {
        let lexicon = TechnicalLexicon::default();
        assert!(lexicon.words().contains(&"FPGA".to_string()));
        assert!(lexicon.words().contains(&"Vivado".to_string()));
        assert!(lexicon.words().contains(&"SystemVerilog".to_string()));
        assert!(lexicon.words().contains(&"PySide6".to_string()));
        assert!(lexicon.words().contains(&"STM32".to_string()));
        assert!(lexicon.words().contains(&"OpenOCD".to_string()));
        assert!(lexicon.words().contains(&"C++".to_string()));
    }

    #[test]
    fn test_validity() {
        assert!(TechnicalLexicon::is_valid("FPGA"));
        assert!(TechnicalLexicon::is_valid("C++"));
        assert!(TechnicalLexicon::is_valid("PySide6"));
        assert!(TechnicalLexicon::is_valid("I²C"));
        assert!(TechnicalLexicon::is_valid("SiO₂"));
        assert!(TechnicalLexicon::is_valid("LiCoO₂"));
        assert!(TechnicalLexicon::is_valid("Wi-Fi"));
        assert!(!TechnicalLexicon::is_valid(""));
        assert!(!TechnicalLexicon::is_valid("#comment"));
        assert!(!TechnicalLexicon::is_valid("12345")); // 純數字
        assert!(!TechnicalLexicon::is_valid("with space"));
        assert!(!TechnicalLexicon::is_valid("name\u{202e}txt"));
        assert!(!TechnicalLexicon::is_valid("name\0"));
    }

    #[test]
    fn test_parse_terms() {
        let content = "\
# This is a comment
FPGA
MyCustomLib
McPhrase _english_something
Invalid line with multiple items
12345
";
        let terms = TechnicalLexicon::parse_terms(content);
        assert_eq!(terms, vec!["FPGA", "MyCustomLib", "McPhrase"]);
    }

    #[test]
    fn test_completions() {
        let lexicon = TechnicalLexicon::default();
        let comps = lexicon.completions("fp");
        assert!(comps.contains(&"FPGA".to_string()));

        let comps = lexicon.completions("py");
        assert!(comps.contains(&"PySide6".to_string()));
        assert!(comps.contains(&"Python".to_string()));

        let comps = lexicon.completions("stm");
        assert_eq!(comps, vec!["STM32"]);

        // 單字元只提供明確大小寫候選，不展開單字
        assert_eq!(lexicon.completions("p"), ["P"]);

        // 完全相同不列出
        assert!(!lexicon.completions("FPGA").contains(&"FPGA".to_string()));

        // 學術拓撲符號補全驗證
        let comps_i2c = lexicon.completions("i2c");
        assert!(comps_i2c.contains(&"I²C".to_string()));

        let comps_sio = lexicon.completions("sio");
        assert!(!comps_sio.contains(&"SiO₂".to_string()));
        assert!(lexicon.completions("sio2").contains(&"SiO₂".to_string()));

        let comps_wifi = lexicon.completions("wifi");
        assert!(comps_wifi.contains(&"Wi-Fi".to_string()));

        let comps_fin = lexicon.completions("fin");
        assert!(comps_fin.contains(&"FinFET".to_string()));
    }
    #[test]
    fn chinese_lookup_is_explicit_exact_and_preserves_ascii_behavior() {
        let terms = vec![
            UserEngineeringTerm { input: "CH4".into(), output: "CH₄".into(), annotation: "燃料".into(), zh_aliases: vec!["甲烷".into()] },
            UserEngineeringTerm { input: "CH4".into(), output: "甲烷".into(), annotation: "氣體".into(), zh_aliases: vec!["甲烷".into()] },
            UserEngineeringTerm { input: "H2O".into(), output: "H₂O".into(), annotation: "水".into(), zh_aliases: vec![] },
        ];
        let lexicon = TechnicalLexicon::default().with_user_terms(terms).unwrap();
        let chinese = lexicon.chinese_candidate_items("甲烷");
        assert_eq!(chinese.iter().map(|c| c.text.as_str()).collect::<Vec<_>>(), ["CH₄"]);
        assert_eq!(chinese[0].annotation.as_deref(), Some("燃料"));
        for query in ["甲", "甲烷濃度", " 甲烷", "燃料", "水溶液", ""] {
            assert!(lexicon.chinese_candidate_items(query).is_empty());
        }
        assert_eq!(lexicon.candidate_items("CH4")[0].text, "CH₄");
        assert_eq!(lexicon.candidate_items("H2O")[0].text, "H₂O");
        assert_eq!(lexicon.candidate_items("H2O2")[0].text, "H₂O₂");
        assert!(!format!("{:?}", chinese[0]).contains("CH₄"));
    }

}
