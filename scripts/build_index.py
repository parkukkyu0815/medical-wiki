#!/usr/bin/env python3
"""knowledge/src/*.yaml과 registry/*.json에서 공용 지식 인덱스와 문서를 만든다.

만드는 것: dist/index.json, dist/docs/*.json, dist/registry.json, knowledge/wiki/*.md, knowledge/TAXONOMY.md, registry/README.md
--check: 저장소의 산출물이 원본과 일치하는지만 확인한다(CI용).
"""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from medwiki import criteria, knowledge, privacy, units  # noqa: E402
from medwiki.util import read_json, sha256, table  # noqa: E402
from medwiki.validate import EVIDENCE_LEVELS  # noqa: E402

KINDS = {"disease": "질환", "symptom": "증상", "test": "검사", "device": "의료기기·검사 장비", "basic": "기초의학", "concept": "개념"}


def claim_hash(pmid, quote):
    return sha256(f"{pmid}\n{quote}")[:24]


def load_sources():
    import yaml
    out = []
    for p in sorted((ROOT / "knowledge/src").rglob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        rel, n, sections, claims = p.relative_to(ROOT), 0, {}, []
        need = {"id", "title", "title_en", "kind", "domain", "terms", "specialties", "version", "last_checked", "sections"}
        extra = need | {"test_keys", "symptoms", "related", "links", "review_status", "reviewer", "hpo", "limits"}
        if need - set(d) or set(d) - extra:
            raise SystemExit(f"{rel}: 없는 항목 {sorted(need - set(d))}, 모르는 항목 {sorted(set(d) - extra)}")
        if d["id"] != p.stem or not knowledge.SAFE_ID.match(d["id"]) or d["kind"] not in KINDS:
            raise SystemExit(f"{rel}: id나 kind가 올바르지 않음")
        for k in d.get("test_keys", []):
            if k not in units.catalog():
                raise SystemExit(f"{rel}: 없는 검사 항목 {k}")
        if bad := set(d.get("symptoms", [])) - set(knowledge.symptom_table()):
            raise SystemExit(f"{rel}: 증상 표(data/symptoms.json)에 없는 증상 {sorted(bad)}")
        for sec, items in d["sections"].items():
            sections[sec] = []
            for it in items:
                n += 1
                it = {"t": it} if isinstance(it, str) else it
                if set(it) - {"t", "p", "q", "l"} or ("p" in it) != ("q" in it) or ("p" in it and it.get("l") not in EVIDENCE_LEVELS):
                    raise SystemExit(f"{rel} {sec}: 근거는 p(PMID), q(원문 문장), l(근거 수준)을 함께 적어야 함: {it}")
                c = {"id": f"c{n}", "section": sec, "text": it["t"].strip(), "status": "unverified"}
                if "p" in it:
                    c.update(pmid=str(it["p"]), quote=re.sub(r"\s+", " ", it["q"]).strip(), level=it["l"])
                sections[sec].append(c)
                claims.append(c)
        out.append({**d, "last_checked": str(d["last_checked"]), "sections": sections, "claims": claims, "source": str(rel)})
    return out


def build():
    ver = read_json(ROOT / "knowledge/verification.json", {"quotes": {}})["quotes"]
    flags = read_json(ROOT / "literature/retractions.json", {"retracted": {}, "corrected": {}})
    files, entries, docs = {}, [], load_sources()
    ids = {d["id"] for d in docs}
    tax = read_json(ROOT / "knowledge/taxonomy.json")
    fields = {f["name"] for g in tax["groups"] for f in g["fields"]}
    if bad := sorted({d["domain"] for d in docs} - fields):
        raise SystemExit(f"분류 체계(knowledge/taxonomy.json)에 없는 분야: {bad}")
    for d in docs:
        for c in d["claims"]:
            v = ver.get(claim_hash(c["pmid"], c["quote"])) if c.get("pmid") else None
            if c.get("pmid") in flags["retracted"]:
                c["status"] = "retracted"
            elif v:
                c.update(status="verified", where=v["where"], via=v["via"], checked_on=v["checked_on"], cite={"title": v["title"], "year": v["year"], "journal": v["journal"]})
        if missing := [x for x in d.get("related", []) if x not in ids]:
            raise SystemExit(f"{d['id']}: 없는 관련 문서 {missing}")
        cited = [c for c in d["claims"] if c.get("pmid")]
        status = d.get("review_status", "source_checked")
        if status == "human_reviewed" and not d.get("reviewer"):
            raise SystemExit(f"{d['id']}: 검토한 의료진(reviewer) 없이 human_reviewed로 표시할 수 없음")
        if status == "source_checked" and (len(cited) < 2 or any(c["status"] != "verified" for c in cited)):
            status = "draft"  # 근거 문장이 모두 대조되지 않았으면 초안이다
        doc = {"id": d["id"], "title": d["title"], "title_en": d["title_en"], "kind": d["kind"], "domain": d["domain"], "terms": d["terms"], "test_keys": d.get("test_keys", []), "symptoms": d.get("symptoms", []), "hpo": d.get("hpo", []),
               "specialties": d["specialties"], "version": str(d["version"]), "review": {"status": status, "last_checked": d["last_checked"], "reviewer": d.get("reviewer")},
               "sections": {s: [{k: v for k, v in c.items() if k not in ("section", "quote", "via", "checked_on", "cite")} for c in cs] for s, cs in d["sections"].items()},
               "claims": d["claims"], "related": d.get("related", []), "links": d.get("links", []), "criteria": [k for k, c in criteria.library().items() if c["condition"] == d["id"]]}
        body = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        if hits := privacy.injection_hits(body):
            raise SystemExit(f"{d['id']}: 명령처럼 보이는 문장 {hits}")
        path, md = f"dist/docs/{d['id']}.json", f"knowledge/wiki/{d['id']}.md"
        files[path], files[md] = body, knowledge.render(doc)
        entries.append({**{k: doc[k] for k in ("id", "title", "title_en", "kind", "domain", "terms", "test_keys", "symptoms", "specialties", "related", "version", "criteria")}, "path": path, "markdown": md, "sha256": sha256(body),
                        "review_status": status, "last_checked": d["last_checked"], "claims": len(d["claims"]), "claims_verified": sum(c["status"] == "verified" for c in d["claims"]), "pmids": sorted({c["pmid"] for c in cited}, key=int)})
    hosp, docr, dev = (read_json(ROOT / f"registry/{n}.json")[n] for n in ("hospitals", "doctors", "devices"))
    hid = {h["id"] for h in hosp}
    for x in docr:
        if x["hospital_id"] not in hid:
            raise SystemExit(f"의료진 {x['id']}: 없는 병원")
    for x in dev:
        if x["doc"] not in {e["id"] for e in entries}:
            raise SystemExit(f"장비 {x['id']}: 없는 지식 문서 {x['doc']}")
    for x in [*hosp, *docr, *dev]:
        v = x["verification"]
        if v["status"] == "verified" and (v.get("method") != "official_page_opened" or not v.get("evidence_urls") or not v.get("checked_on")):
            raise SystemExit(f"{x['id']}: 공식 페이지를 직접 연 근거 없이 verified로 표시할 수 없음")
    if hits := privacy.injection_hits(json.dumps([hosp, docr, dev], ensure_ascii=False)):
        raise SystemExit(f"registry: 명령처럼 보이는 문장 {hits}")
    reg = json.dumps({"hospitals": hosp, "doctors": docr, "devices": dev}, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    files["dist/registry.json"] = reg
    index = {"format": "medwiki-index/1", "notice": "일반 의학 정보. 의료진 검토를 받지 않은 문서가 있으므로 review_status를 확인할 것.",
             "docs": entries, "files": {"registry": {"path": "dist/registry.json", "sha256": sha256(reg)}}, "retracted_pmids": sorted(flags["retracted"]), "corrected_pmids": sorted(flags["corrected"]),
             "counts": {"docs": len(entries), "claims": sum(e["claims"] for e in entries), "claims_verified": sum(e["claims_verified"] for e in entries), "hospitals": len(hosp), "doctors": len(docr), "devices": len(dev),
                        "hospitals_verified": sum(x["verification"]["status"] == "verified" for x in hosp), "doctors_verified": sum(x["verification"]["status"] == "verified" for x in docr), "devices_verified": sum(x["verification"]["status"] == "verified" for x in dev)}}
    index["content_sha256"] = sha256(json.dumps(index, ensure_ascii=False, sort_keys=True))
    files["dist/index.json"] = json.dumps(index, ensure_ascii=False, indent=1) + "\n"
    dom = {}
    for e in entries:
        dom.setdefault((KINDS[e["kind"]], e["domain"]), []).append(e)
    o = ["<!-- 자동 생성: scripts/build_index.py -->", "# 공용 의학 지식 목록", "", f"문서 {len(entries)}건, 주장 {index['counts']['claims']}개 가운데 원문 문장 확인 {index['counts']['claims_verified']}개. 의료진이 검토한 문서는 {sum(e['review_status'] == 'human_reviewed' for e in entries)}건입니다.", ""]
    for (k, dn), es in sorted(dom.items()):
        o += [f"## {k} · {dn}", "", table(["문서", "상태", "확인된 주장", "확인일"], [[f"[{e['title']}]({e['id']}.md)", knowledge.REVIEW_KO[e["review_status"]], f"{e['claims_verified']}/{e['claims']}", e["last_checked"]] for e in es]), ""]
    files["knowledge/wiki/index.md"] = "\n".join(o)
    o = ["<!-- 자동 생성: scripts/build_index.py. 분류는 knowledge/taxonomy.json에서 고친다 -->", "# 지식 분류 체계와 채워진 정도", "", tax["note"], "", "문서가 0인 분야는 아직 비어 있다는 뜻이다.", ""]
    for g in tax["groups"]:
        o += [f"## {g['name']}", "", table(["분야", "다루는 것", "관련 진료과", "문서"], [[f["name"], f["covers"], f.get("dept", "-"), ", ".join(f"[{e['title']}](wiki/{e['id']}.md)" for e in entries if e["domain"] == f["name"]) or "0"] for f in g["fields"]]), ""]
    files["knowledge/TAXONOMY.md"] = "\n".join(o)
    st = {"verified": "공식 페이지 확인", "needs_check": "확인 필요 후보"}
    hn = {h["id"]: h["name"] for h in hosp}
    link = lambda x, n: f"[{n}]({x})" if x else "미확인"
    count = lambda h, k: sum(x["hospital_id"] == h and x["verification"]["status"] == k for x in docr)
    head = "<!-- 자동 생성: scripts/build_index.py -->"
    files["registry/README.md"] = "\n".join([head, "# 병원·의료진·장비 등록 현황", "", "`공식 페이지 확인`은 병원 공식 페이지를 직접 열어 본 경우만입니다. `확인 필요 후보`는 추천 대상이 아닙니다. 순위나 평가가 아니라 병원이 공개한 진료 분야를 옮긴 목록입니다.", "", "## 병원", "",
        table(["병원", "지역", "상태", "확인일", "의료진(공식 확인)", "의료진(확인 필요)", "공식 홈페이지"], [[f"[{h['name']}](wiki/{h['id']}.md)", h["region"], st[h["verification"]["status"]], h["verification"].get("checked_on") or "", str(count(h["id"], "verified")), str(count(h["id"], "needs_check")), link(h.get("url"), "열기")] for h in hosp]), "", "## 장비", "",
        table(["장비", "제조사", "종류", "상태", "근거"], [[f"[{x['name']}](wiki/devices.md)", x["manufacturer"], x["category"], st[x["verification"]["status"]], link(next(iter(x["verification"].get("evidence_urls", [])), None), "열기")] for x in dev]), ""])
    o = [head, "# 장비 정보", "", "제조사 설명서를 직접 읽은 것만 `공식 페이지 확인`입니다. 성능 수치는 제조사가 발표한 값입니다. 장비 정보는 내 검사에 그 장비가 쓰였다는 뜻이 아닙니다.", ""]
    for x in dev:
        o += [f"## {x['name']} ({x['manufacturer']})", "", f"- 상태: {st[x['verification']['status']]} · 확인일 {x['verification']['checked_on']} · " + " · ".join(link(u, "근거") for u in x["verification"]["evidence_urls"])]
        for k, label in (("document", "읽은 문서"), ("models", "모델"), ("principle", "측정 원리"), ("purpose", "목적"), ("do_not_use", "쓰면 안 되는 경우"), ("conditions", "측정 조건"), ("limits", "한계"), ("error_factors", "오류 요인"), ("manufacturer_reported", "제조사 발표 성능"), ("version_note", "판에 따른 차이"), ("uncertain", "확인하지 못한 것")):
            if x.get(k):
                o.append(f"- {label}: {'; '.join(x[k]) if isinstance(x[k], list) else x[k]}")
        o += [f"- 관련 지식: [{x['doc']}](../../knowledge/wiki/{x['doc']}.md)", ""]
    files["registry/wiki/devices.md"] = "\n".join(o)
    for h in hosp:
        mark = lambda x: "" if x["status"] == "verified" else " (확인 필요)"
        o = [head, f"# {h['name']}", "", f"상태: {st[h['verification']['status']]} · 확인일 {h['verification']['checked_on']} · {link(h.get('url'), '공식 홈페이지')}", ""]
        for k, label in (("address", "주소"), ("phone", "전화"), ("first_visit", "초진"), ("referral", "의뢰서"), ("booking", "예약 주소"), ("branches", "분원")):
            o.append(f"- {label}: {h.get(k) or '미확인'}")
        o += [f"- 확인하지 못한 것: {', '.join(h.get('uncertain', [])) or '없음'}", "", "## 센터·클리닉", "", ", ".join(c["name"] + mark(c) for c in h["centers"]) or "미확인", "", "## 검사", ""]
        o += [f"- {t['name']}{mark(t)}: {t.get('note') or ''} {link(t.get('url'), '근거')}" for t in h["tests"]] or ["미확인"]
        o += ["", "## 의료진", "", table(["이름", "진료과", "직책", "공식 진료 분야", "예약 제한", "상태", "근거"], [[x["name"], x.get("department") or "", x.get("position") or "", ", ".join(x["official_focus"]) or "적혀 있지 않음", x.get("restrictions") or "", st[x["verification"]["status"]], link(x.get("official_url"), "열기")] for x in docr if x["hospital_id"] == h["id"]]), ""]
        files[f"registry/wiki/{h['id']}.md"] = "\n".join(o)
    return files, index


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    files, index = build()
    managed = {str(p.relative_to(ROOT)) for d in ("dist", "knowledge/wiki") for p in (ROOT / d).rglob("*") if p.is_file()}
    stale = [n for n, t in files.items() if not (ROOT / n).exists() or (ROOT / n).read_text(encoding="utf-8") != t] + sorted(managed - set(files))
    if a.check:
        print("\n".join(["산출물이 원본과 다릅니다:"] + stale) if stale else "산출물이 원본과 일치합니다")
        return 1 if stale else 0
    for n in managed - set(files):
        (ROOT / n).unlink()
    for n, t in files.items():
        (ROOT / n).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / n).write_text(t, encoding="utf-8")
    print(json.dumps(index["counts"], ensure_ascii=False), "바뀐 파일", len(stale))
    print("초안:", ", ".join(e["id"] for e in index["docs"] if e["review_status"] == "draft") or "없음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
