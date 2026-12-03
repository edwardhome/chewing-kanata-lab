# Common English completion data

This separate offline resource contains exactly 50,000 unique lowercase ASCII
spellings (2–32 letters), including common inflected forms. It is not a list of
50,000 lemmas and does not promise a measured percentage of language coverage.

Selection intersects SCOWL spelling data (size 70, American and British variants,
variant level 1, ordinary categories) with wordfreq 3.1.1 English frequencies.
Words are ranked by descending Zipf hundredths, with ASCII spelling as the tie
breaker. Only the top 50,000 are kept. Case-only names, one-letter words,
contractions, punctuation, numbers and multiword phrases are excluded here.
The existing alphabet, chemical, technical, user and Chinese dictionaries are
independent and unchanged. This resource uses public data, never typing history.

`words.tsv` is alphabetically sorted, one `word<TAB>rank<LF>` per line; ranks are
unique 0–49,999 (lower is more frequent). See `manifest.json` for exact source
revisions, input/output SHA-256, filtering and the observed frequency cutoff.
The wordfreq usage snapshot ends around 2021; it is not live trending vocabulary.

## Attribution and redistribution

The generated word/rank dataset is distributed under **CC BY-SA 4.0**. This data
license is distinct from the MIT implementation code. Redistribution must retain
these notices and the accompanying license; adaptations of the dataset must
identify their changes and follow its share-alike terms.

- SCOWL / English Speller Database: Copyright 2000–2026 Kevin Atkinson, including
  the credited original contributors. Source: https://github.com/en-wl/wordlist
  at `7e99edab8e32f9f9ea2b15f249ca8d4d67237410` (`rel-2026.02.25`). Its full
  `SCOWL-Copyright.txt` is retained. The selected word list does not use
  Australian spellings or sizes above 80.
- wordfreq 3.1.1: Copyright 2022 **Robyn Speer**. Source:
  https://github.com/rspeer/wordfreq . Retain `wordfreq-NOTICE.md`, including
  attribution to the SUBTLEX authors (Marc Brysbaert et al.), the freely available
  SUBTLEX data, OpenSubtitles, Google Books Ngrams and the other listed sources.
  The notice is preserved from commit
  `912caf64b657478d1dff1138efdc078947d54bb1`; the runtime frequency data is the
  pinned 3.1.1 release, not that repository's latest development snapshot.
- `wordfreq-LICENSE.txt` covers the build-time Apache-licensed software;
  `CC-BY-SA-4.0.txt` covers the redistributed derived data.

Changes made by this project: spell-check filtering, lowercase ASCII/length
filtering, selecting 50,000 entries, deterministic ranking, and TSV conversion.
No third-party definitions or example sentences are bundled.

## Rebuilding

In an isolated build environment install `wordfreq==3.1.1`, check out the SCOWL
revision above, and run `python combine.py create-db scowl.db` inside its checkout.
From this project run:

```sh
python scripts/build_common_english.py --scowl /path/to/pinned/scowl
```

The generator verifies both input data digests. It has no networking or personal
dictionary access. Only the resulting public data and notices are shipped; users
do not need Python, SCOWL, wordfreq, Ollama or an internet connection at runtime.
