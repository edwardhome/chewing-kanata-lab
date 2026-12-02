use chewing_policy_core::{candidate_snapshot::{CandidateSnapshot,CandidateSource},
    engineering_lexicon::EngineeringLexicon, technical_lexicon::TechnicalLexicon,
    shift_letter::{ASCIIComposition,ShiftLetterSession},user_engineering::UserEngineeringTerm};

#[test]
fn alphabet_has_explicit_case_choices_without_prefix_expansion() {
    let lexicon=TechnicalLexicon::default();
    for lower in b'a'..=b'z' {
        for letter in [lower,lower.to_ascii_uppercase()] {
            let raw=(letter as char).to_string();
            let other=if letter.is_ascii_lowercase(){letter.to_ascii_uppercase()}else{letter.to_ascii_lowercase()};
            let composition=ASCIIComposition::new(&raw,None,0,&lexicon);
            assert_eq!(composition.display(),raw);
            assert_eq!(composition.candidates,vec![raw,(other as char).to_string()]);
        }
    }
    let session=ShiftLetterSession::start_with_letter('F',&lexicon);
    assert_eq!(session.composition.display(),"F");
    assert_eq!(session.composition.selected_index,0);
    assert!(lexicon.candidate_items("1").is_empty());
}

#[test]
fn formulas_require_exact_codes_and_preserve_ascii_until_selected() {
    let lexicon=TechnicalLexicon::default();
    for (raw,formatted) in [("H2O","H₂O"),("H2O2","H₂O₂"),("CH4","CH₄"),("SiO2","SiO₂"),("CO2","CO₂"),("CaCO3","CaCO₃")] {
        let composition=ASCIIComposition::new(raw,None,0,&lexicon);
        assert_eq!(composition.display(),raw);assert_eq!(composition.candidates[0],raw);
        assert!(composition.candidates.iter().any(|s|s==formatted));
        let (exact,prefix)=EngineeringLexicon::bundled().matches(raw);
        assert!(exact.iter().any(|c|c.text==formatted));
        assert!(!prefix.iter().any(|c|c.text=="H₂O₂"));
    }
    for incomplete in ["SiO","CaCO","CH"] {
        let (exact,prefix)=EngineeringLexicon::bundled().matches(incomplete);
        assert!(exact.is_empty());assert!(prefix.is_empty());
    }
    assert_eq!(ASCIIComposition::new("H2O",None,0,&lexicon).candidates,vec!["H2O","H₂O"]);
}

#[test]
fn native_chinese_candidates_never_mix_conversion_aliases_or_learned_order() {
    let lexicon=TechnicalLexicon::default().with_user_terms(vec![UserEngineeringTerm{
        input:"CH4".into(),output:"CH₄".into(),annotation:"甲烷".into(),zh_aliases:vec!["甲烷".into()],
    }]).unwrap();
    // Explicit conversion remains available, but the ordinary native constructor
    // accepts neither that result nor a shared lexicon, so learned ordering wins.
    assert_eq!(lexicon.chinese_candidate_items("甲烷")[0].text,"CH₄");
    assert!(lexicon.candidate_items("甲烷").is_empty());
    let native=vec!["甲烷".into(),"甲灣".into(),"甲彎".into()];
    let snapshot=CandidateSnapshot::native_chinese(4,"甲烷",&native,2).unwrap();
    assert_eq!(snapshot.items().iter().map(|c|c.commit_text()).collect::<Vec<_>>(),["甲烷","甲灣","甲彎"]);
    assert!(snapshot.items().iter().all(|c|c.source()==CandidateSource::Native));
    assert_eq!(snapshot.native_unlearn_index(1,0,4,"甲烷"),Some(2));
}

#[test]
fn common_english_words_and_abbreviations_stay_in_ascii_lane() {
    let lexicon=TechnicalLexicon::default();
    for (prefix,word) in [("volt","voltage"),("calib","calibration"),("meas","measurement"),("adc","ADC"),("uart","UART")] {
        assert!(lexicon.candidate_items(prefix).iter().any(|c|c.text==word));
        assert!(lexicon.chinese_candidate_items(word).is_empty());
    }
    assert!(lexicon.candidate_items("電壓").is_empty());
}
