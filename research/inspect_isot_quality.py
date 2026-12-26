"""Inspect short ISOT bodies and verify lexical near-duplicate pairs; never split data."""

import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from audit_isot import checksum, fingerprint, normalise


TOKEN = re.compile(r"\w+", re.UNICODE)
MEDIA = re.compile(r"watch|video|audio|speech|interview|pic\.twitter|https?://|youtu|meme|commercial|clip|live feed|listen|photo|graphic|language warning|language alert", re.I)
CLAIM_LIKE_ROWS = {11840, 13235, 15061, 14856, 13723, 12652, 13335, 13438, 13976, 11607, 12822, 12497, 11355, 12401, 12748}


def shingle_strings(text):
    words = TOKEN.findall(normalise(text))
    if not words:
        return set()
    if len(words) < 5:
        return {tuple(words)}
    return {tuple(words[i:i + 5]) for i in range(len(words) - 4)}


def hashed_shingles(text):
    return {int.from_bytes(hashlib.blake2b(" ".join(s).encode(), digest_size=8).digest(), "big")
            for s in shingle_strings(text)}


def similarity_pairs(sets, threshold=0.8, progress=False):
    """Length/prefix-filtered Jaccard join, exact over supplied feature sets."""
    df = Counter()
    for features in sets:
        df.update(features)
    postings = defaultdict(list)
    order = sorted(range(len(sets)), key=lambda i: (len(sets[i]), i))
    for position, i in enumerate(order):
        current = sets[i]
        if not current:
            continue
        minimum_size = math.ceil(threshold * len(current) - 1e-10)
        prefix_size = len(current) - minimum_size + 1
        prefix = sorted(current, key=lambda feature: (df[feature], feature))[:prefix_size]
        candidates = set()
        for feature in prefix:
            candidates.update(j for j in postings[feature] if len(sets[j]) >= minimum_size)
        for j in sorted(candidates):
            common = len(current & sets[j])
            union = len(current) + len(sets[j]) - common
            if common + 1e-10 >= threshold * union:
                yield j, i, common / union
        for feature in prefix:
            postings[feature].append(i)
        if progress and (position + 1) % 5000 == 0:
            print(f"Compared {position + 1}/{len(order)} unique bodies", flush=True)


def short_category(text, rows):
    s = normalise(text)
    numbers = {int(row["id"].rsplit(":", 1)[1]) for row in rows}
    if "document.createelement" in s or "tc_widget_loader" in s:
        return "embedded_script"
    if re.fullmatch(r"https?://\S+", s):
        return "url_only"
    if re.match(r"^(via\s*:|read more\s*:|for more on)", s):
        return "source_or_read_more_only"
    if numbers & CLAIM_LIKE_ROWS:
        return "claim_like_or_headline_fragment"
    if MEDIA.search(s):
        return "media_or_external_content_teaser"
    return "commentary_or_incomplete_fragment"


def components(size, edges):
    parents = list(range(size))

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for a, b in edges:
        x, y = find(a), find(b)
        parents[max(x, y)] = min(x, y)
    grouped = defaultdict(list)
    for i in range(size):
        grouped[find(i)].append(i)
    return [members for members in grouped.values() if len(members) > 1]


def main():
    root = Path(__file__).resolve().parents[1]
    out = root / "reports/dataset_audit"
    original = json.loads((out / "isot_audit.json").read_text(encoding="utf-8"))
    docs, body_index = [], {}
    blank = Counter()
    for filename, label in [("Fake.csv", "fake"), ("True.csv", "real")]:
        path = root / "data/raw/isot" / filename
        if checksum(path) != original["files"][filename]["sha256"]:
            raise ValueError(f"Raw snapshot differs: {filename}")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for number, row in enumerate(csv.DictReader(stream), 1):
                body = normalise(row["text"])
                if not body:
                    blank[label] += 1
                    continue
                key = fingerprint(body)
                member = {"id": f"isot:{filename}:{number}", "label": label}
                if key in body_index:
                    docs[body_index[key]]["records"].append(member)
                else:
                    body_index[key] = len(docs)
                    docs.append({"body_sha256": key, "text": row["text"], "title": row["title"],
                                 "words": len(row["text"].split()), "records": [member]})
    assert len(docs) == original["normalised_nonempty_body_duplicates"]["unique_groups"]
    short_groups = []
    for doc in docs:
        if doc["words"] < 20:
            category = short_category(doc["text"], doc["records"])
            short_groups.append({"body_sha256": doc["body_sha256"], "word_count": doc["words"],
                                 "category": category, "recommendation": "quarantine_from_article_baseline",
                                 "records": doc["records"]})
    print(f"Loaded {len(docs)} unique bodies; {len(short_groups)} short-body groups", flush=True)
    sets = []
    for i, doc in enumerate(docs):
        sets.append(hashed_shingles(doc["text"]))
        if (i + 1) % 5000 == 0:
            print(f"Shingled {i + 1}/{len(docs)}", flush=True)
    edges = []
    for a, b, hashed_score in similarity_pairs(sets, progress=True):
        sa, sb = shingle_strings(docs[a]["text"]), shingle_strings(docs[b]["text"])
        score = len(sa & sb) / len(sa | sb)
        if score >= 0.8 - 1e-10:
            edges.append({"a": a, "b": b, "jaccard": score,
                          "cross_label": {r["label"] for r in docs[a]["records"]} != {r["label"] for r in docs[b]["records"]}})
    groups = components(len(docs), [(edge["a"], edge["b"]) for edge in edges])
    short_keys = {item["body_sha256"] for item in short_groups}
    eligible = [i for i, doc in enumerate(docs) if doc["body_sha256"] not in short_keys]
    eligible_set = set(eligible)
    eligible_edges = [e for e in edges if e["a"] in eligible_set and e["b"] in eligible_set]
    eligible_groups = [g for g in components(len(docs), [(e["a"], e["b"]) for e in eligible_edges])]
    cross_groups = [g for g in eligible_groups if len({r["label"] for i in g for r in docs[i]["records"]}) > 1]
    counts = Counter(r["label"] for item in short_groups for r in item["records"])
    categories = Counter()
    unique_categories = Counter()
    for item in short_groups:
        categories[item["category"]] += len(item["records"])
        unique_categories[item["category"]] += 1
    retained = Counter(docs[i]["records"][0]["label"] for i in eligible)
    summary = {
        "script_sha256": checksum(Path(__file__)), "input_files": original["files"],
        "short_bodies": {"records_by_class": dict(counts), "unique_bodies": len(short_groups),
                         "records_by_descriptive_category": dict(categories), "unique_bodies_by_category": dict(unique_categories),
                         "category_method": "Deterministic descriptive heuristics with explicit row-ID overrides for reviewed claim-like fragments; categories are not truth labels. Recommend quarantine of this audited ID set for the complete-article baseline, not a product-wide minimum length."},
        "near_duplicate_method": {"normalisation": "NFKC + casefold; Unicode word tokens, punctuation ignored; sets of contiguous 5-word shingles. Bodies under 5 tokens use a single whole-body token tuple.",
                                  "candidate_search": "Length-filtered, globally frequency-ordered prefix join at Jaccard >= 0.80 over 64-bit BLAKE2b shingle fingerprints. Accepted pairs verified with exact token-tuple sets.",
                                  "coverage": "All distinct nonblank normalised bodies from both classes. Complete threshold join over fingerprint sets, not sampling/LSH; no fuzzy paraphrase, containment-only or semantic equivalence guarantee.",
                                  "threshold": 0.8, "shingle_words": 5,
                                  "grouping": "Connected components of verified pairs; endpoints connected through a chain need not directly meet the threshold."},
        "near_duplicate_results": {"pairs_at_0_80": len(edges), "pairs_at_0_90": sum(e["jaccard"] >= .9 for e in edges),
                                   "pairs_at_0_95": sum(e["jaccard"] >= .95 for e in edges),
                                   "cross_label_pairs": sum(e["cross_label"] for e in edges),
                                   "components": len(groups), "unique_bodies_in_components": sum(map(len, groups)),
                                   "largest_component": max(map(len, groups), default=0),
                                   "after_short_quarantine": {"pairs": len(eligible_edges), "components": len(eligible_groups),
                                                              "unique_bodies_in_components": sum(map(len, eligible_groups)),
                                                              "largest_component": max(map(len, eligible_groups), default=0),
                                                              "cross_label_components": len(cross_groups)}},
        "provisional_after_blank_short_and_normalised_dedup": {"retained_by_class": dict(retained), "total": sum(retained.values()),
                                                               "policy": "Projection only. Retain all distinct near-duplicate versions but constrain their groups to one partition; do not automatically delete them or relabel conflicts."},
    }
    # Store IDs, hashes and scores only; raw article text remains in ignored raw CSVs.
    membership = [{"index": i, "body_sha256": d["body_sha256"], "short": d["body_sha256"] in short_keys, "records": d["records"]}
                  for i, d in enumerate(docs)]
    for filename, payload in [("isot_quality_summary.json", summary), ("isot_short_review.json", short_groups),
                              ("isot_near_duplicates.json", {"documents": membership, "pairs": edges, "components": groups})]:
        (out / filename).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for filename, _ in [("Fake.csv", "fake"), ("True.csv", "real")]:
        assert checksum(root / "data/raw/isot" / filename) == original["files"][filename]["sha256"]
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
