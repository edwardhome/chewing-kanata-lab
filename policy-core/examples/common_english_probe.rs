//! Synthetic performance and result probe. Never reads personal typing data.
use chewing_policy_core::{common_english::CommonEnglishLexicon, technical_lexicon::TechnicalLexicon};
use std::{hint::black_box, time::Instant};

fn main() {
    let start = Instant::now();
    let common = CommonEnglishLexicon::bundled();
    let init_us = start.elapsed().as_micros();
    let lexicon = TechnicalLexicon::default();
    let mut durations = Vec::new();
    let queries = ["co", "in", "re", "pro", "con", "proj", "me", "de", "trans", "zz", "H2O", "SiO2", "PrOj"];
    for _ in 0..1000 { for prefix in queries {
        let start = Instant::now();
        black_box(lexicon.candidate_items(black_box(prefix)));
        durations.push(start.elapsed().as_nanos());
    }}
    durations.sort_unstable();
    let samples: Vec<_> = ["proj", "conf", "me", "in", "PROJ"].iter()
        .map(|p| serde_json::json!({"prefix": p, "general_candidates": common.completions(p, 5)})).collect();
    println!("{}", serde_json::json!({"initialization_us":init_us,"queries":durations.len(),
        "p50_ns":durations[durations.len()/2],"p95_ns":durations[durations.len()*95/100],
        "p99_ns":durations[durations.len()*99/100],"max_ns":durations.last(),"samples":samples}));
}
