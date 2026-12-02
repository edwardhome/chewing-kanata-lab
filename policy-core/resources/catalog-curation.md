# Bundled English and formula additions

This catalog contains 170 entries: the existing 104, 26 alphabet entries covering
52 ASCII letter forms, 24 common engineering words, 8 abbreviations, and 8 common
chemical formulas. The additions are manually curated facts and original short
Traditional Chinese labels, not a copied third-party dictionary or model output.
Existing upstream copyright and AI-Bopomofo MIT notices remain in place.

Each added formula records its primary reference in `sources`: PubChem compound
records or SEMI AUX030 gas-code guidance. Only names and established formulas are
used; no third-party descriptive passages, hazard advice, or licensed databases
are redistributed. ASCII and reviewed Unicode variants are explicit outputs;
this is not a chemical parser or an automatic digit-to-subscript algorithm.

Alphabet entries are exact-only and offer case alternatives only after explicit
selection. Chemical entries containing numeric formulas are exact-only, including
previously bundled water/peroxide and silicon dioxide. Material-name prefix
completion remains available where it was already supported. User-defined and
shared catalogs retain their own existing matching rules.

Ordinary native Chinese selection uses `CandidateSnapshot::native_chinese` and
keeps native learned phrases and their order. Explicit Chinese alias conversion
APIs and stored shared Chinese entries remain intact but do not belong in that
menu. English/formula candidates use the separate ASCII composition path, with
the exact text typed by the user first and no replacement before selection.
