"""자료 입력: 원본 등록, 검사표 초안 추출, 검증 후 원장에 추가."""
from __future__ import annotations
import re
import shutil
from pathlib import Path

from . import minischema, textsource, units, validate
from .store import SCHEMA, Repo, normalize_event, source_id
from .util import FAIL, MedwikiError, sha256


def register_original(r: Repo, meta: dict, file: str | None) -> dict:
    """원본을 originals/(Git 제외)에 복사하고 해시만 원장에 남긴다. 파일이 없으면 해시 없이 등록되고 원문 대조는 UNVERIFIED로 남는다."""
    s = {k: v for k, v in meta.items() if k != "file"}
    s.setdefault("patient_id", r.patient_id)
    s.setdefault("patient_check", {"result": "unchecked"})
    if file:
        p = Path(file)
        if not p.is_file():
            raise MedwikiError(f"원본 파일이 없습니다: {file}")
        raw = p.read_bytes()
        s["sha256"], s["ext"] = sha256(raw), p.suffix.lower().lstrip(".") or "txt"
        s.setdefault("kind", "image" if s["ext"] in textsource.IMAGE else "document")
        pages, _, _ = textsource.pages_of(p)
        if pages:
            s.setdefault("pages", len(pages))
    s.setdefault("kind", "conversation" if s.get("text") else "document")
    s.setdefault("id", source_id(s.get("title", ""), s.get("document_date", ""), s.get("sha256") or sha256(s.get("title", "") + s.get("text", ""))))
    return s


def prepare(r: Repo, batch: dict) -> tuple[list, dict]:
    """묶음의 출처와 사건을 원장 항목으로 바꾼다. 이미 있는 것은 건너뛰고 이유를 남긴다."""
    if set(batch) - {"sources", "events", "note"}:
        raise MedwikiError("묶음 파일에는 sources, events, note만 쓸 수 있습니다")
    items, alias, skipped, copies = [], {}, [], []
    known_src, known_ev = r.sources, set(r.all_events)
    by_hash = {s["sha256"]: s["id"] for s in known_src.values() if s.get("sha256")}
    for n, meta in enumerate(batch.get("sources", []), 1):
        meta = dict(meta)
        ref = meta.pop("ref", f"@{n}")
        file = meta.get("file")
        s = register_original(r, meta, file)
        if s.get("sha256") in by_hash:
            alias[ref] = by_hash[s["sha256"]]
            skipped.append({"what": "source", "id": alias[ref], "why": "같은 파일이 이미 등록됨"})
        elif s["id"] in known_src:
            alias[ref] = s["id"]
            skipped.append({"what": "source", "id": s["id"], "why": "이미 등록된 출처"})
        else:
            alias[ref] = s["id"]
            items.append(("source", s))
            if s.get("sha256"):
                by_hash[s["sha256"]] = s["id"]
                copies.append((file, s))
    for ev in batch.get("events", []):
        ev = dict(ev)
        ev.setdefault("patient_id", r.patient_id)
        src = dict(ev.get("source") or {})
        src["id"] = alias.get(src.get("id"), src.get("id"))
        ev["source"] = {k: v for k, v in src.items() if v is not None}
        ev = normalize_event(ev)
        if ev["id"] in known_ev:
            state = r.state(ev["id"]) if ev["id"] in r.all_events else "이 묶음 안"
            hint = {"retracted": ". 철회된 기록이다. 되살리려면 supersedes에 이 번호를 적은 새 사건을 넣는다", "superseded": ". 이미 정정된 기록이다. 되돌리려면 supersedes에 지금 유효한 사건 번호를 적는다"}.get(state, "")
            skipped.append({"what": "event", "id": ev["id"], "why": f"같은 내용이 이미 있음({state}){hint}"})
            continue
        known_ev.add(ev["id"])
        items.append(("event", ev))
    return items, {"skipped": skipped, "copies": copies}


def add(r: Repo, batch: dict, by: str, dry_run=False) -> dict:
    """새 항목 때문에 생긴 FAIL이 하나라도 있으면 아무것도 쓰지 않는다."""
    items, info = prepare(r, batch)
    return commit_items(r, items, info, by, dry_run)


def commit_items(r: Repo, items, info, by, dry_run=False) -> dict:
    new_ids = {b.get("id") for _, b in items}
    new_src = {b["id"] for k, b in items if k == "source" and "id" in b}
    # 아직 복사하지 않은 원본도 대조할 수 있게 먼저 복사하되, 거부되면 되돌린다.
    placed = []
    for file, s in info["copies"]:
        if minischema.errors(s, minischema.subschema(SCHEMA, "source")):
            continue  # 형식이 틀린 출처는 복사하지 않는다(번호가 폴더 밖을 가리킬 수 있다). 아래 구조 검증에서 거부된다
        dst = r.originals_dir() / f"{s['id']}.{s['ext']}"
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dst)
            placed.append(dst)
    ok = False
    try:
        before = {(f["layer"], f["message"], f["ref"]) for f in validate.run(r)["findings"] if f["status"] == FAIL}
        after = validate.run(r.preview(items))
        fresh = [f for f in after["findings"] if f["ref"] in new_ids or (f["status"] == FAIL and (f["layer"], f["message"], f["ref"]) not in before)]
        blocked = [f for f in fresh if f["status"] == FAIL]
        # 정정으로 새 문제가 다른 사건에 생기는 경우까지 본다
        result = {"added": [b["id"] for k, b in items if k == "event"], "sources": sorted(new_src), "skipped": info["skipped"],
                  "findings": [f for f in fresh if f["status"] != "PASS"], "blocked": bool(blocked), "written": False}
        if blocked or dry_run or not items:
            return result
        r.append(items, by)
        ok = result["written"] = True
        return result
    finally:
        if not ok:
            for p in placed:
                p.unlink(missing_ok=True)


ROW = re.compile(r"^\s*(?:\d{1,3}[.)]?\s+)?(?P<name>(?=[^\s]*[^\W\d_])\S[^\n]*?)\s{1,}(?P<cmp>[<>≤≥]=?)?\s*(?P<val>-?\d[\d,]*(?:\.\d+)?)\s*(?P<flag>[HL▲▼↑↓])?\s+(?P<rest>.*)$")
RANGE = re.compile(r"(?P<low>\d+(?:\.\d+)?)\s*[-~–]\s*(?P<high>\d+(?:\.\d+)?)|(?P<op>[<>≤≥]|미만|이하)\s*(?P<bound>\d+(?:\.\d+)?)")
HAS_RESULT = re.compile(r"\d\s*(?:%|㎎|[a-zA-Zμµ]{1,5}/|mmHg)|음성|양성|검출|\b(?:negative|positive|trace|reactive)\b|[(\s][+±-][)\s]*$", re.I)
CMP = {"≤": "<=", "≥": ">="}


def draft_from_text(pages: list[str]) -> tuple[list[dict], list[str]]:
    """'검사명 값 단위 참고범위' 꼴의 줄을 사건 초안으로 바꾼다. 확실하지 않은 줄은 버리지 않고 따로 돌려준다."""
    drafts, unsure = [], []
    for pno, page in enumerate(pages, 1):
        for line in page.splitlines():
            m = ROW.match(line)
            if not m:
                if HAS_RESULT.search(line):  # 숫자 결과로 읽지 못했지만 결과로 보이는 줄. 말없이 버리지 않는다
                    unsure.append(f"{pno}쪽(직접 옮겨야 함): {line.strip()}")
                continue
            name = re.sub(r"\s{2,}.*", "", m["name"]).strip(" :|")
            key = units.find_test(name)
            for part in re.split(r"[()/]", name) if not key else []:
                key = key or units.find_test(part)
            rest = m["rest"].strip()
            if not key:
                if re.search(r"[a-zA-Z%㎎/]", rest):
                    unsure.append(f"{pno}쪽: {line.strip()}")
                continue
            cat = units.catalog()[key]
            unit = next((t.strip("()") for t in re.split(r"\s+", rest) if units.ucum(t.strip("()")) in cat["units"]), None)
            d = {"name": name, "test_key": key, "value": m["val"].replace(",", "")}
            if unit:
                d["unit"] = unit
            else:
                unsure.append(f"{pno}쪽(단위 확인 필요): {line.strip()}")
            if m["cmp"]:
                d["comparator"] = CMP.get(m["cmp"], m["cmp"])
            flag = m["flag"] or next((t for t in rest.split() if t in ("H", "L", "▲", "▼", "↑", "↓")), None)
            if flag:
                d["flag"] = flag
            g = RANGE.search(rest.replace(unit or "\0", " ", 1))
            if g:
                d["ref"] = {"low": g["low"], "high": g["high"]} if g["low"] else ({"high": g["bound"]} if g["op"] in ("<", "≤", "미만", "이하") else {"low": g["bound"]})
                d["ref"]["text"] = g.group()
            drafts.append({"type": "test_result", "title": name, "assertion": "device_measurement", "data": d, "source": {"id": "@1", "page": pno, "quote": line.strip()}})
    return drafts, unsure


def extract(file: str, title=None, institution=None, dates=None, matched_basis=None) -> dict:
    """입력 초안. 날짜와 환자 확인은 호출한 쪽이 확인해 준 값만 채운다. 찾은 날짜를 스스로 고르지 않는다."""
    pages, how, reliable = textsource.pages_of(Path(file))
    if pages is None:
        raise MedwikiError(f"글자를 읽지 못했습니다: {how}. 이미지로 직접 읽고 묶음 파일을 작성하세요")
    drafts, unsure = draft_from_text(pages)
    text = "\n".join(pages)
    from . import privacy
    found = sorted(set(re.findall(r"(?:19|20)\d{2}\s*[-./년]\s*\d{1,2}\s*[-./월]\s*\d{1,2}", text)))
    src = {"ref": "@1", "file": str(file), "title": title or "(문서 제목을 적으세요)", "patient_check": {"result": "matched", "basis": matched_basis} if matched_basis else {"result": "unchecked"}}
    day = next(iter((dates or {}).values()), None)
    src |= {k: v for k, v in (("institution", institution), ("document_date", day)) if v}
    return {
        "method": how, "reliable": reliable, "pages": len(pages), "date_candidates": found, "unsure_lines": unsure,
        "identifiers_found": sorted({k for _, k in privacy.scan_text(text)}), "injection_like": privacy.injection_hits(text),
        "batch": {"sources": [src], "events": [d | {"dates": dict(dates or {})} | ({"institution": institution} if institution else {}) for d in drafts]},
    }
