"""가설 관리. 반대 근거 없이 저장할 수 없고, 확률 숫자를 쓸 수 없다. 원장(사실)과는 다른 파일에 둔다."""
from __future__ import annotations
from .store import Repo
from .util import MedwikiError, canonical, now_iso, read_json, sha256, today, write_json
from .validate import PERCENT_GUESS, hypotheses

STATUS = ("open", "supported", "weakened", "closed")
CERTAINTY = ("low", "moderate", "high")
REQUIRED = {"title": "가설 내용", "supporting": "지지 근거", "alternatives": "대체 가설", "missing": "누락된 정보", "unexplained": "설명하지 못하는 증상", "certainty": "불확실성(low/moderate/high)", "author_type": "작성 주체(ai/human)"}
FIELDS = set(REQUIRED) | {"opposing", "opposing_search", "next_checks", "status", "topics", "bias_check"}


def _save(r: Repo, hs):
    write_json(r.root / "analysis/hypotheses.json", {"notice": "이 파일은 AI 또는 사람이 세운 가설이다. 진단이나 의무기록이 아니다.", "hypotheses": hs})


def check(r: Repo, h: dict):
    bad = [f"{ko}({k}) 없음" for k, ko in REQUIRED.items() if k not in h]
    bad += [f"알 수 없는 항목: {k}" for k in h if k not in FIELDS | {"id", "created_at", "history", "reviewed_seq", "updated_at"}]
    if not h.get("opposing") and not h.get("opposing_search"):
        bad.append("반대 근거(opposing) 또는 찾아봤지만 없었다는 기록(opposing_search: 어디서 어떤 말로 찾았는지)이 필요함")
    if not h.get("supporting"):
        bad.append("지지 근거가 비어 있음")
    if not h.get("alternatives"):
        bad.append("대체 가설이 하나 이상 필요함")
    if h.get("certainty") not in CERTAINTY:
        bad.append("certainty는 low, moderate, high 중 하나. 퍼센트는 쓸 수 없음")
    if h.get("status", "open") not in STATUS:
        bad.append(f"status는 {', '.join(STATUS)} 중 하나")
    if PERCENT_GUESS.search(str({k: v for k, v in h.items() if k != "history"})):
        bad.append("검증된 예측모델 없이 확률·퍼센트를 적을 수 없음")
    for side in ("supporting", "opposing"):
        for e in h.get(side, []):
            if not isinstance(e, dict) or not ({"event", "claim", "pmid"} & set(e)) or not e.get("text"):
                bad.append(f"{side} 근거에는 text와 함께 event, claim, pmid 중 하나가 필요함")
            elif e.get("event") and r.all_events.get(e["event"]) is None:
                bad.append(f"없는 기록을 근거로 씀: {e['event']}")
    if bad:
        raise MedwikiError("가설을 저장할 수 없습니다: " + "; ".join(bad))


def _pin(r: Repo, h: dict):
    """인용한 지식 문서의 해시를 적어 두어, 나중에 문서가 바뀌면 재검토 대상이 되게 한다."""
    docs = {d["id"]: d["sha256"] for d in read_json(r.root / "knowledge.lock.json", {}).get("docs", [])}
    for side in ("supporting", "opposing"):
        for e in h.get(side, []):
            doc = (e.get("claim") or "").partition("#")[0]
            if doc in docs:
                e["doc_sha256"] = docs[doc]


def add(r: Repo, h: dict, by: str) -> dict:
    h = dict(h)
    h.setdefault("status", "open")
    check(r, h)
    _pin(r, h)
    h["id"] = "hyp-" + sha256(canonical([r.patient_id, h["title"]]))[:8]
    hs = hypotheses(r)
    if any(x["id"] == h["id"] for x in hs):
        raise MedwikiError(f"같은 제목의 가설이 있습니다: {h['id']}. update를 쓰세요")
    h.update(created_at=now_iso(), updated_at=now_iso(), reviewed_seq=len(r.entries), history=[{"at": now_iso(), "by": by, "change": "처음 작성", "ledger_seq": len(r.entries)}])
    _save(r, hs + [h])
    return h


def update(r: Repo, hid: str, patch: dict, reason: str, by: str) -> dict:
    if not reason:
        raise MedwikiError("변경 이유가 필요합니다")
    hs = hypotheses(r)
    h = next((x for x in hs if x["id"] == hid), None)
    if not h:
        raise MedwikiError(f"없는 가설: {hid}")
    if set(patch) - FIELDS:
        raise MedwikiError(f"바꿀 수 없는 항목: {', '.join(set(patch) - FIELDS)}")
    before = {k: h.get(k) for k in patch}
    new = h | patch
    check(r, new)
    _pin(r, new)
    new.update(updated_at=now_iso(), reviewed_seq=len(r.entries))
    new["history"] = h["history"] + [{"at": now_iso(), "by": by, "change": reason, "before": before, "ledger_seq": len(r.entries)}]
    _save(r, [new if x["id"] == hid else x for x in hs])
    return new


def recheck(r: Repo) -> list[dict]:
    """마지막 검토 이후의 기록 가운데 가설과 관련된 것, 근거가 정정된 것을 찾는다."""
    from .retrieve import event_text, matches
    out, evs = [], r.all_events
    for h in hypotheses(r):
        if h["status"] == "closed":
            continue
        why = [{"reason": "근거로 쓴 기록이 정정·철회됨", "event": e["event"]} for s in ("supporting", "opposing") for e in h.get(s, []) if e.get("event") and r.state(e["event"]) != "active"]
        words = set(h.get("topics", []))
        for e in [*h["supporting"], *h.get("opposing", [])]:
            if e.get("event") in evs:
                d = evs[e["event"]]["data"]
                words |= {d.get("test_key") or d.get("name") or evs[e["event"]]["title"]}
        for e in r.entries[h["reviewed_seq"]:]:
            b = e["body"]
            if e["kind"] == "event" and r.state(b["id"]) == "active" and (b["data"].get("test_key") in words or any(matches(w, event_text(b)) for w in words if w)):
                why.append({"reason": "검토 이후 관련 기록이 추가됨", "event": b["id"]})
        if why:
            out.append({"hypothesis": h["id"], "title": h["title"], "why": why})
    return out


def save_analysis(r: Repo, a: dict, by: str) -> str:
    """분석 결과를 당시의 원장 판과 공용 지식 커밋에 묶어 보존한다. 한 번 저장한 파일은 고치지 않는다."""
    allowed = {"question", "answer", "events", "docs", "evidence", "criteria", "verification", "limits", "replaces"}
    if set(a) - allowed or not a.get("question") or not a.get("answer"):
        raise MedwikiError(f"분석에는 question과 answer가 필요하고, 쓸 수 있는 항목은 {', '.join(sorted(allowed))}")
    if PERCENT_GUESS.search(a["answer"]):
        raise MedwikiError("검증된 예측모델 없이 확률·퍼센트를 적을 수 없습니다")
    miss = [e for e in a.get("events", []) if e not in r.all_events]
    if miss:
        raise MedwikiError(f"없는 기록: {', '.join(miss)}")
    lock = read_json(r.root / "knowledge.lock.json", {})
    docs = {d["id"]: d for d in lock.get("docs", [])}
    lost = [d for d in a.get("docs", []) if d not in docs]
    if lost:
        raise MedwikiError(f"캐시에 없는 지식 문서: {', '.join(lost)}. 먼저 knowledge sync를 실행하세요")
    rec = {**a, "patient_id": r.patient_id, "created_at": now_iso(), "by": by, "author_type": "ai", "ledger_head": r.head, "ledger_seq": len(r.entries),
           "knowledge": {"repository": lock.get("repository"), "commit": lock.get("commit"), "docs": [{"id": d, "sha256": docs[d]["sha256"]} for d in a.get("docs", [])]}}
    name = f"{today()}-{sha256(canonical(rec))[:8]}.json"
    write_json(r.root / "analysis-history" / name, rec)
    return f"analysis-history/{name}"
