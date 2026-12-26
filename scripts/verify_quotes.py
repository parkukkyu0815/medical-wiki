#!/usr/bin/env python3
"""지식 문서와 진단 기준의 근거 문장이 원문에 실제로 있는지 대조해 knowledge/verification.json에 남긴다.

사용법: python3 scripts/verify_quotes.py --cache <DisMech references_cache 폴더> --cache-label dismech@<커밋>
문장을 고치면 해시가 달라져 확인 기록이 사라지므로, 대조하지 않은 문장이 '확인됨'으로 남을 수 없다.
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from build_index import claim_hash, load_sources  # noqa: E402
from medwiki import criteria  # noqa: E402
from medwiki.textsource import squash  # noqa: E402
from medwiki.util import read_json, sha256, today, write_json  # noqa: E402


def cached(path):
    raw = path.read_bytes()
    head, _, body = raw.decode("utf-8", "replace").partition("\n---\n")
    get = lambda k: (re.search(rf"^{k}: (.*)$", head, re.M) or [0, ""])[1].strip("\"' ")
    types = re.search(r"^publication_types:\n((?:- .*\n?)+)", head + "\n", re.M)
    return {"sha256": sha256(raw), "title": get("title"), "year": get("year"), "journal": get("journal"), "content": get("content_type"),
            "types": [t[2:].strip("\"' ") for t in types[1].splitlines()] if types else [], "body": body}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--cache-label", required=True)
    a = ap.parse_args()
    todo = [(f"{d['id']}", c) for d in load_sources() for c in d["claims"] if c.get("pmid")]
    todo += [(f"criteria:{k}", q | {"where": q["where"]}) for k, c in criteria.library().items() for q in c["source"]["quotes"]]
    old, out, bad = read_json(ROOT / "knowledge/verification.json", {"quotes": {}})["quotes"], {}, []
    for ref, c in todo:
        h, f = claim_hash(c["pmid"], c["quote"]), pathlib.Path(a.cache) / f"PMID_{c['pmid']}.md"
        if not f.exists():
            if h in old:
                out[h] = old[h]
            else:
                bad.append(f"{ref}: PMID {c['pmid']} 원문이 캐시에 없음")
            continue
        p = cached(f)
        if len(c["quote"]) < 25 or squash(c["quote"]).lower() not in squash(p["body"]).lower():
            bad.append(f"{ref}: PMID {c['pmid']} 원문에서 찾지 못함: {c['quote'][:70]}")
            continue
        where = "abstract" if p["content"] == "abstract_only" else "full_text"
        out[h] = {"pmid": c["pmid"], "where": where, "via": a.cache_label, "source_sha256": p["sha256"], "title": p["title"], "year": p["year"], "journal": p["journal"], "publication_types": p["types"], "checked_on": old.get(h, {}).get("checked_on", today())}
    write_json(ROOT / "knowledge/verification.json", {"note": "근거 문장이 원문에 글자 그대로 있는지만 확인한 기록이다. 주장이 의학적으로 옳은지 검토한 기록이 아니다.", "quotes": dict(sorted(out.items()))})
    print(f"확인 {len(out)}건, 실패 {len(bad)}건")
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
