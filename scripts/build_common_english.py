#!/usr/bin/env python3
"""Build the offline English list from pinned, public spelling/frequency data.

Build-time only: pip install wordfreq==3.1.1, then run with a SCOWL checkout
at rel-2026.02.25 whose scowl.db was built with combine.py create-db.
No user vocabulary or input history is read.
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys

SCOWL_COMMIT = "7e99edab8e32f9f9ea2b15f249ca8d4d67237410"
COUNT = 50_000
FREQUENCY_SHA256 = "dffae8066b78dce0a6667cf5f58e567054f902674667090a7ac8a8a44628b05c"
SPELLING_SHA256 = "72401d9b2fab7efb0defad08aa7727e8a7e1b6f7877074751f755d8d24aa783f"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scowl", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "policy-core/resources/common-english")
    args = parser.parse_args()
    import wordfreq

    if importlib.metadata.version("wordfreq") != "3.1.1":
        raise SystemExit("wordfreq must be exactly 3.1.1")
    frequency_data = Path(wordfreq.__file__).parent / "data/large_en.msgpack.gz"
    if hashlib.sha256(frequency_data.read_bytes()).hexdigest() != FREQUENCY_SHA256:
        raise SystemExit("Unexpected wordfreq English data digest")
    checkout = args.scowl.resolve()
    commit = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if commit != SCOWL_COMMIT:
        raise SystemExit("Unexpected SCOWL source revision")
    if subprocess.check_output(["git", "-C", str(checkout), "diff", "HEAD", "--"], text=True):
        raise SystemExit("Tracked SCOWL source must be unmodified")
    command = [sys.executable, str(checkout / "scowl"), "--db", str(checkout / "scowl.db"),
               "word-list", "70", "A,B,Z", "1", "--categories="]
    raw = subprocess.check_output(command, cwd=checkout, text=True)
    # Do not lowercase names into ordinary words or include digits, symbols,
    # contractions, multiword phrases, or locale-dependent spellings.
    words = sorted({w for w in raw.splitlines() if re.fullmatch(r"[a-z]{2,32}", w)})
    if hashlib.sha256(("\n".join(words) + "\n").encode()).hexdigest() != SPELLING_SHA256:
        raise SystemExit("Unexpected spelling-list digest; review source/DB changes first")
    ranked = sorted(((round(wordfreq.zipf_frequency(w, "en", wordlist="large") * 100), w)
                     for w in words), key=lambda item: (-item[0], item[1]))
    if len(ranked) < COUNT or ranked[COUNT - 1][0] <= 0:
        raise SystemExit("Not enough spelling-validated words with observed frequency")
    selected = sorted((word, rank) for rank, (_, word) in enumerate(ranked[:COUNT]))
    data = "".join(f"{word}\t{rank}\n" for word, rank in selected).encode("ascii")
    manifest = {
        "schema_version": 1, "count": COUNT,
        "format": "ASCII word TAB frequency rank (0 is most frequent), LF; sorted by word",
        "data_license": "CC-BY-SA-4.0; SCOWL attribution also retained",
        "data_sha256": hashlib.sha256(data).hexdigest(), "data_bytes": len(data),
        "scowl": {"repository": "https://github.com/en-wl/wordlist", "commit": commit,
                  "selection": "word-list 70 A,B,Z 1 --categories=; lowercase ASCII letters, length 2..32",
                  "eligible_count": len(words),
                  "eligible_sha256": hashlib.sha256(("\n".join(words) + "\n").encode()).hexdigest()},
        "wordfreq": {"repository": "https://github.com/rspeer/wordfreq", "version": "3.1.1",
                     "data_sha256": hashlib.sha256(frequency_data.read_bytes()).hexdigest(),
                     "language": "en", "wordlist": "large", "usage_snapshot_through": "2021",
                     "cutoff_zipf_hundredths": ranked[COUNT - 1][0]},
        "ranking": "descending wordfreq Zipf hundredths, then ascending ASCII spelling; top 50000",
        "exclusions": "One-letter words, uppercase-only names, digits, punctuation, non-ASCII and multiword phrases are excluded from this general completion list only. Existing engineering and alphabet catalogs remain independent.",
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "words.tsv").write_bytes(data)
    (args.output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("count", "data_sha256", "data_bytes")}, indent=2))


if __name__ == "__main__":
    main()
