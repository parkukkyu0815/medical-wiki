"""PubMed 문헌 수집. LLM 없이 메타데이터 수집, 변경·철회 감지까지만 하고 내용 해석은 검토 대기열에 남긴다.

NCBI E-utilities 사용 지침에 맞춰 초당 3회 이하로 요청한다. 초록 전문은 저장하지 않는다.
"""
from __future__ import annotations
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

from .knowledge import term_hit
from .textsource import squash
from .util import MedwikiError, canonical, now_iso, read_json, sha256, today, write_json, write_text

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TYPES = [("Practice Guideline", "guideline"), ("Guideline", "guideline"), ("Consensus Statement", "consensus"), ("Consensus Development Conference", "consensus"), ("Meta-Analysis", "systematic_review"), ("Systematic Review", "systematic_review"),
         ("Randomized Controlled Trial", "rct"), ("Observational Study", "cohort"), ("Case Reports", "case_report"), ("Review", "review"), ("Editorial", "expert_opinion"), ("Comment", "expert_opinion")]
OVERLAP = 3  # 색인이 늦게 들어오는 논문을 놓치지 않으려고 겹쳐 조회하는 날 수


class Http:
    def __init__(self, delay=0.4, tries=3):
        self.delay, self.tries, self.last = delay, tries, 0.0

    def __call__(self, tool: str, params: dict) -> bytes:
        body = urllib.parse.urlencode({**params, "db": "pubmed", "tool": "medical-wiki"}).encode()
        for n in range(self.tries):
            time.sleep(max(0, self.delay - (time.monotonic() - self.last)))
            self.last = time.monotonic()
            try:
                with urllib.request.urlopen(urllib.request.Request(BASE + tool, data=body, headers={"User-Agent": "medical-wiki-literature"}), timeout=40) as f:
                    return f.read()
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                err = e
                time.sleep(2 ** n)
        raise MedwikiError(f"PubMed 요청 실패: {err}")


def esearch(http, term: str, start: str, end: str, cap=500) -> list[str]:
    ids, total = [], None
    while total is None or (len(ids) < min(total, cap)):
        r = json.loads(http("esearch.fcgi", {"term": term, "retmode": "json", "retmax": 200, "retstart": len(ids), "datetype": "edat", "mindate": start.replace("-", "/"), "maxdate": end.replace("-", "/")}))["esearchresult"]
        if "ERROR" in r or "idlist" not in r:
            raise MedwikiError(f"PubMed 검색 오류: {r.get('ERROR', '응답 형식')}")
        total = int(r["count"])
        if not r["idlist"]:
            break
        ids += r["idlist"]
    if total and total > cap:  # 오래 멈췄다가 다시 돌 때도 빠진 기간을 메울 수 있게 기간을 반으로 나눈다
        a, b = date.fromisoformat(start), date.fromisoformat(end)
        if a >= b:
            raise MedwikiError(f"하루 결과 {total}건이 한도 {cap}건을 넘음. 검색식을 좁히세요")
        mid = a + (b - a) // 2
        return list(dict.fromkeys(esearch(http, term, start, mid.isoformat(), cap) + esearch(http, term, (mid + timedelta(days=1)).isoformat(), end, cap)))
    return ids


def _text(el) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


def parse(xml: bytes) -> list[dict]:
    out = []
    for a in ET.fromstring(xml).iter("PubmedArticle"):
        c = a.find("MedlineCitation")
        art = c.find("Article")
        types = [_text(t) for t in art.iter("PublicationType")]
        ids = {i.get("IdType"): _text(i) for i in a.findall("PubmedData/ArticleIdList/ArticleId")}
        d = art.find("Journal/JournalIssue/PubDate")
        pub = "-".join(x for x in (_text(d.find("Year")), _text(d.find("Month")), _text(d.find("Day"))) if x) if d is not None else ""
        corr = [{"type": x.get("RefType"), "pmid": _text(x.find("PMID")) or None} for x in c.iter("CommentsCorrections") if x.get("RefType") in ("RetractionIn", "ErratumIn", "ExpressionOfConcernIn", "UpdateIn", "CorrectedandRepublishedIn")]
        abstract = " ".join(_text(t) for t in art.findall("Abstract/AbstractText"))
        out.append({
            "pmid": _text(c.find("PMID")), "doi": ids.get("doi"), "title": _text(art.find("ArticleTitle")), "journal": _text(art.find("Journal/ISOAbbreviation")) or _text(art.find("Journal/Title")),
            "published": pub or _text(d.find("MedlineDate") if d is not None else None), "publication_types": types, "level": next((lv for t, lv in TYPES if t in types), "unknown"),
            "population_mesh": [_text(m) for m in c.findall("MeshHeadingList/MeshHeading/DescriptorName") if _text(m) in ("Humans", "Animals", "Adult", "Aged", "Child", "Adolescent", "Female", "Male", "Pregnancy")],
            "retracted": "Retracted Publication" in types or any(x["type"] == "RetractionIn" for x in corr), "corrections": corr, "has_abstract": bool(abstract), "_abstract": abstract,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{_text(c.find('PMID'))}/"})
    return out


def efetch(http, ids) -> list[dict]:
    out = []
    for i in range(0, len(ids), 100):
        out += parse(http("efetch.fcgi", {"id": ",".join(ids[i:i + 100]), "retmode": "xml"}))
    return out


class Library:
    """공용 저장소의 literature/ 폴더."""
    def __init__(self, root):
        self.dir = Path(root) / "literature"
        self.root = Path(root)
        self.topics = read_json(self.dir / "topics.json")["topics"]
        self.state = read_json(self.dir / "state.json", {"topics": {}, "retraction_check": None})
        self.articles = {p.stem: read_json(p) for p in sorted((self.dir / "articles").glob("*.json"))}
        self.queue = read_json(self.dir / "review-queue.json", {"items": []})
        idx = Path(root) / "dist/index.json"
        self.index = read_json(idx) if idx.exists() else {"docs": []}

    def known(self) -> dict:
        return {a["pmid"]: a for y in self.articles.values() for a in y["articles"]}

    def save(self):
        write_json(self.dir / "state.json", self.state)
        for y, v in self.articles.items():
            v["articles"].sort(key=lambda a: int(a["pmid"]))
            write_json(self.dir / "articles" / f"{y}.json", v)
        write_json(self.dir / "review-queue.json", self.queue)
        self._queue_md()

    def _queue_md(self):
        from .util import table
        op = [i for i in self.queue["items"] if i["status"] == "open"]
        op.sort(key=lambda i: (i["priority"], i["found_on"]), reverse=False)
        write_text(self.dir / "REVIEW_QUEUE.md", "<!-- 자동 생성. 처리 방법은 skills/research-monitoring/SKILL.md -->\n# 검토 대기 문헌\n\n제목과 서지 정보만 모은 목록입니다. 내용을 읽기 전에는 결론을 적지 마세요.\n\n" + f"대기 {len(op)}건" + (" (앞 200건만 표시)" if len(op) > 200 else "") + "\n\n" +
                   table(["우선", "PMID", "제목", "종류", "이유", "관련 문서"], [[i["priority"], f"[{i['pmid']}]({i['url']})", i["title"], i["level"], i["reason"], ", ".join(i["docs"])] for i in op[:200]]) + "\n")

    def related(self, art: dict) -> list[str]:
        text = art["title"] + " " + art.get("_abstract", "")
        return [d["id"] for d in self.index["docs"] if any(term_hit(t, text) for t in [d.get("title_en", ""), *d["terms"]] if t and re.search("[A-Za-z]", t))][:6]

    def enqueue(self, art, reason, docs, priority, key=None):
        k = key or f"{art['pmid']}:{reason}"
        if any(i["key"] == k for i in self.queue["items"]):
            return False
        self.queue["items"].append({"key": k, "pmid": art["pmid"], "title": art["title"], "url": art["url"], "level": art["level"], "reason": reason, "docs": docs, "priority": priority, "found_on": today(), "status": "open"})
        return True

    def due(self, kind=None, force=False) -> list[dict]:
        out = []
        for t in self.topics:
            last = self.state["topics"].get(t["id"], {}).get("last_success")
            if (not kind or t["kind"] == kind) and (force or not last or (date.fromisoformat(today()) - date.fromisoformat(last)).days >= t["every_days"]):
                out.append(t)
        return out

    def collect(self, http, kind=None, force=False, first_days=30) -> dict:
        """주제마다 마지막 성공 다음부터 오늘까지 조회한다. 실패한 주제는 성공 시점이 그대로라 다음 실행이 빠진 기간을 메운다."""
        res = {"ok": [], "failed": [], "new": 0}
        known = self.known()
        for t in self.due(kind, force):
            st = self.state["topics"].setdefault(t["id"], {})
            start = (date.fromisoformat(st["last_success"]) - timedelta(days=OVERLAP) if st.get("last_success") else date.fromisoformat(today()) - timedelta(days=first_days)).isoformat()
            try:
                hits = esearch(http, t["query"], start, today())
                for i in set(hits) & set(known):
                    if t["id"] not in known[i].setdefault("topics", []):
                        known[i]["topics"].append(t["id"])
                ids = [i for i in hits if i not in known]
                arts = efetch(http, ids) if ids else []
            except (MedwikiError, ET.ParseError, ValueError, KeyError) as e:
                st["last_error"] = {"at": now_iso(), "error": str(e)[:200]}
                res["failed"].append({"topic": t["id"], "error": str(e)[:200]})
                continue
            for a in arts:
                docs = self.related(a)
                if a["level"] in ("guideline", "consensus", "systematic_review", "rct") or t["kind"] == "guideline":
                    self.enqueue(a, "새 진료지침·합의문" if a["level"] in ("guideline", "consensus") else "새 근거", docs, 1 if a["level"] in ("guideline", "consensus") else 2)
                rec = {k: v for k, v in a.items() if k != "_abstract"} | {"topics": [t["id"]], "first_seen": today(), "docs": docs, "reviewed": False,
                       "findings": None, "limitations": None, "note": "내용 미검토. 제목만으로 결론을 쓰지 않는다."}
                self.articles.setdefault(today()[:4], {"articles": []})["articles"].append(rec)
                known[a["pmid"]] = rec
                res["new"] += 1
            st.update(last_success=today(), last_window=[start, today()], last_found=len(ids))
            st.pop("last_error", None)
            res["ok"].append(t["id"])
        return res

    def cited(self) -> dict:
        out: dict = {}
        for d in self.index["docs"]:
            for p in d.get("pmids", []):
                out.setdefault(p, []).append(d["id"])
        return out

    def check_retractions(self, http) -> dict:
        """지식 문서가 인용한 논문과 수집한 논문의 철회·정정 여부를 다시 확인한다."""
        cited, known = self.cited(), self.known()
        ids = sorted(set(cited) | {p for p, a in known.items() if a["level"] in ("guideline", "consensus", "systematic_review", "rct")}, key=int)
        arts = efetch(http, ids)
        found = {"checked": len(arts), "not_returned": sorted(set(ids) - {a["pmid"] for a in arts}), "retracted": [], "corrected": []}
        flags = read_json(self.dir / "retractions.json", {"retracted": {}, "corrected": {}})
        for a in arts:
            docs = cited.get(a["pmid"], [])
            if a["retracted"]:
                found["retracted"].append(a["pmid"])
                flags["retracted"].setdefault(a["pmid"], {"found_on": today(), "docs": docs})
                if docs:
                    self.enqueue(a, "인용한 논문이 철회됨", docs, 0)
            for c in a["corrections"]:
                if c["type"] in ("ErratumIn", "ExpressionOfConcernIn", "UpdateIn", "CorrectedandRepublishedIn") and docs:
                    found["corrected"].append(a["pmid"])
                    flags["corrected"].setdefault(a["pmid"], []).append(c) if c not in flags["corrected"].get(a["pmid"], []) else None
                    self.enqueue(a, {"ErratumIn": "정정 공고", "ExpressionOfConcernIn": "우려 표명", "UpdateIn": "개정판 발표", "CorrectedandRepublishedIn": "수정 재출판"}[c["type"]], docs, 1, f"{a['pmid']}:{c['type']}:{c['pmid']}")
            if a["pmid"] in known:
                known[a["pmid"]].update(retracted=a["retracted"], corrections=a["corrections"])
        write_json(self.dir / "retractions.json", flags)
        self.state["retraction_check"] = {"at": now_iso(), "checked": len(arts), "not_returned": len(found["not_returned"])}
        return found

    def verify_quotes(self, http) -> list[dict]:
        """'초록에서 확인'이라고 적힌 근거 문장을 PubMed의 현재 초록과 다시 대조한다. 본문에서 확인한 문장은 대상이 아니다."""
        claims = []
        for d in self.index["docs"]:
            for c in read_json(self.root / d["path"])["claims"]:
                if c["status"] == "verified":
                    claims.append((d["id"], c))
        arts = {a["pmid"]: a for a in efetch(http, sorted({c["pmid"] for _, c in claims}, key=int))}
        out = []
        for doc, c in claims:
            a = arts.get(c["pmid"])
            if not a or c.get("where") != "abstract":
                st = "UNVERIFIED"
            else:
                st = "PASS" if squash(c["quote"]) in squash(a["_abstract"]) else "FAIL"
            out.append({"claim": f"{doc}#{c['id']}", "pmid": c["pmid"], "status": st, "why": "" if st != "UNVERIFIED" else "PubMed에서 받지 못함" if not a else "본문 문장이라 초록으로 대조할 수 없음"})
        return out
