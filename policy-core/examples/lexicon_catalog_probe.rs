//! Public/synthetic catalog probe for comparing a candidate lane across versions.
use chewing_policy_core::{technical_lexicon::{TechnicalLexicon, BUILTIN_TERMS}, user_engineering::UserEngineeringTerm};
use std::collections::{BTreeMap, BTreeSet};
fn main() {
    let source = std::env::args().nth(1).expect("public engineering catalog path");
    let catalog: serde_json::Value = serde_json::from_slice(&std::fs::read(source).unwrap()).unwrap();
    let mut queries = BTreeSet::new();
    let mut add = |word: &str| {
        for text in [word.to_string(), word.to_ascii_lowercase(), word.to_ascii_uppercase()] {
            for (i, _) in text.char_indices().skip(1) { queries.insert(text[..i].to_string()); }
            queries.insert(text);
        }
    };
    for term in catalog["terms"].as_array().unwrap() {
        for alias in term["aliases"].as_array().unwrap() { add(alias.as_str().unwrap()); }
    }
    for word in BUILTIN_TERMS { add(word); }
    for word in ["x2o", "projectcustom", "In", "AS", "RAM", "iOS"] { add(word); }
    let lexicon = TechnicalLexicon::new(&["projectcustom".into()]).with_user_terms(vec![UserEngineeringTerm {
        input: "x2o".into(), output: "X₂O".into(), annotation: "合成測試".into(), zh_aliases: Vec::new(),
    }]).unwrap();
    let result: BTreeMap<_,_> = queries.into_iter().map(|query| {
        let items: Vec<_> = lexicon.candidate_items(&query).into_iter().map(|c| serde_json::json!({"text":c.text,"annotation":c.annotation})).collect();
        (query,items)
    }).collect();
    println!("{}", serde_json::to_string(&result).unwrap());
}
