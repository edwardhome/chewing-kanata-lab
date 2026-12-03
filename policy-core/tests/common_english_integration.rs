// SPDX-License-Identifier: MIT
// Cases drafted by AGY; adapted and reviewed against the actual selection API.
use chewing_policy_core::{
    candidate_snapshot::{CandidateSnapshot, CandidateSource},
    common_english::CommonEnglishLexicon,
    shift_letter::{ASCIIComposition, CompositionAction, CompositionResult},
    technical_lexicon::TechnicalLexicon,
};

#[test]
fn custom_eight_entries_preserve_order_without_common_eviction() {
    let custom: Vec<String> = (b'a'..=b'h').rev().map(|ch| format!("projecta{}", ch as char)).collect();
    let lexicon = TechnicalLexicon::new(&custom);
    let expected: Vec<String> = (b'a'..=b'h').map(|ch| format!("projecta{}", ch as char)).collect();
    let texts: Vec<_> = lexicon.candidate_items("proj").into_iter().map(|c| c.text).collect();
    assert_eq!(texts, expected);
    let comp = ASCIIComposition::new("proj", None, 0, &lexicon);
    assert_eq!(comp.candidates[0], "proj");
    assert_eq!(comp.candidates.len(), 9);
    for (idx, expected) in comp.candidates.iter().enumerate() {
        let CompositionResult::Updated(selected) = comp.applying(CompositionAction::Select(idx), &lexicon) else { panic!("selection must not commit automatically"); };
        assert_eq!(selected.raw, "proj");
        assert!(matches!(selected.applying(CompositionAction::Enter, &lexicon),
            CompositionResult::Commit(ref text) if text == expected));
    }
}

#[test]
fn chemical_formulas_keep_exact_raw_first_and_unicode_without_general_words() {
    let lexicon = TechnicalLexicon::default();
    for (raw, formatted) in [("H2O", "H₂O"), ("SiO2", "SiO₂"), ("CH4", "CH₄"), ("H2O2", "H₂O₂")] {
        assert!(CommonEnglishLexicon::bundled().completions(raw, 16).is_empty());
        let comp = ASCIIComposition::new(raw, None, 0, &lexicon);
        assert_eq!(comp.candidates, [raw, formatted]);
        assert_eq!(comp.raw, raw);
        assert_eq!(comp.display(), raw);
    }
}

#[test]
fn non_trailing_cursor_empty_and_33_char_inputs_do_not_corrupt_raw() {
    let lexicon = TechnicalLexicon::default();
    let comp = ASCIIComposition::new("project", None, 0, &lexicon);
    let CompositionResult::Updated(mid) = comp.applying(CompositionAction::Left, &lexicon) else { panic!("cursor movement"); };
    assert_eq!(mid.candidates, ["project"]);
    assert_eq!(mid.cursor, 6);
    assert!(matches!(mid.applying(CompositionAction::Enter, &lexicon), CompositionResult::Commit(ref text) if text == "project"));
    for raw in [String::new(), "a".repeat(32), "a".repeat(33)] {
        let comp = ASCIIComposition::new(&raw, None, 0, &lexicon);
        assert_eq!(comp.raw, raw);
        assert_eq!(comp.candidates.len(), usize::from(!raw.is_empty()));
        assert!(matches!(comp.applying(CompositionAction::Enter, &lexicon), CompositionResult::Commit(ref text) if text == &raw));
    }
}

#[test]
fn overlapping_custom_words_keep_priority_and_leave_eight_unique_suggestions() {
    let custom = ["the", "that", "this", "they", "there"].map(String::from);
    let lexicon = TechnicalLexicon::new(&custom);
    let comp = ASCIIComposition::new("th", None, 0, &lexicon);
    assert_eq!(comp.candidates.len(), 9);
    assert_eq!(&comp.candidates[..6], ["th", "that", "the", "there", "they", "this"]);
    assert_eq!(comp.candidates.iter().collect::<std::collections::BTreeSet<_>>().len(), 9);
    let default = TechnicalLexicon::default();
    for (prefix, expected) in [("Th", "The"), ("TH", "THE")] {
        let comp = ASCIIComposition::new(prefix, None, 0, &default);
        assert_eq!(comp.candidates[0], prefix);
        assert!(comp.candidates.iter().any(|word| word == expected));
        assert!(!comp.candidates.iter().any(|word| word == "THem"));
    }
    for raw in ["camelC", "mA", "tH"] {
        assert!(CommonEnglishLexicon::bundled().completions(raw, 16).is_empty());
        assert_eq!(ASCIIComposition::new(raw, None, 0, &default).display(), raw);
    }
}

#[test]
fn native_chinese_snapshot_keeps_all_native_and_order() {
    let input = vec!["甲烷".to_string(), "甲灣".to_string()];
    let snapshot = CandidateSnapshot::native_chinese(1, "甲烷", &input, 1).unwrap();
    assert_eq!(snapshot.items().iter().map(|c| c.commit_text()).collect::<Vec<_>>(), ["甲烷", "甲灣"]);
    assert!(snapshot.items().iter().all(|c| c.source() == CandidateSource::Native));
    assert_eq!(snapshot.native_unlearn_index(1, 0, 1, "甲烷"), Some(1));
}

#[test]
fn fresh_input_rebuilds_general_words_and_never_autocommits() {
    let lexicon = TechnicalLexicon::default();
    for raw in ["proj", "Proj", "PROJ", "co", "In", "AS", "RAM"] {
        let comp = ASCIIComposition::new(raw, None, 0, &lexicon);
        assert_eq!(comp.display(), raw);
        assert_eq!(comp.raw, raw);
        assert_eq!(comp.selected_index, 0);
        assert_eq!(comp.candidates.iter().collect::<std::collections::BTreeSet<_>>().len(), comp.candidates.len());
        assert!(matches!(comp.applying(CompositionAction::Enter, &lexicon), CompositionResult::Commit(ref text) if text == raw));
    }
    for raw in ["co2", "utf8", "camelCase", "maA", "iOS", "foo ba", "c++"] {
        assert!(CommonEnglishLexicon::bundled().completions(raw, 16).is_empty());
        assert_eq!(ASCIIComposition::new(raw, None, 0, &lexicon).display(), raw);
    }
    let comp = ASCIIComposition::new("proj", None, 0, &lexicon);
    assert_eq!(&comp.candidates[..4], ["proj", "project", "projects", "projected"]);
    let CompositionResult::Updated(selected) = comp.applying(CompositionAction::Select(1), &lexicon) else { panic!("explicit selection"); };
    let CompositionResult::Updated(restored) = selected.applying(CompositionAction::Escape, &lexicon) else { panic!("restore raw"); };
    assert_eq!(restored.display(), "proj");
}
