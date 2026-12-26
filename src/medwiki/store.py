"""개인 저장소의 기준 기록: 추가 전용 원장 records/ledger.jsonl.

한 줄이 한 항목이며 앞 항목의 해시를 이어 받는다. 정정은 새 사건이 supersedes로 이전 사건을 대체하는 방식이고
이전 줄은 지우거나 고치지 않는다. AI의 해석은 이 원장에 들어오지 못한다(assertion에 해당 값이 없다).
"""
from __future__ import annotations
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import minischema, units
from .util import DATA, MedwikiError, canonical, now_iso, parse_partial, read_json, rounded_or_none, sha256, write_text

KINDS = ("source", "event", "retract", "attest")
GENESIS = "0" * 64
SCHEMA = read_json(DATA / "schemas/record.schema.json")
TYPE_KO = {
    "profile": "기본 정보", "family_history": "가족력", "condition": "질환", "procedure": "시술·수술", "hospitalization": "입원",
    "allergy": "알레르기", "adverse_reaction": "약물 부작용", "lifestyle": "생활 습관", "checkup": "건강검진", "test_result": "검사 결과",
    "imaging_report": "영상 판독", "test_order": "검사 일정", "encounter": "진료", "clinician_statement": "의료진 소견",
    "prescription": "처방", "medication": "복용 약", "supplement": "영양제", "immunization": "예방접종", "symptom": "증상",
    "symptom_episode": "증상 발생", "appointment": "예약", "open_issue": "미해결 문제", "visit_outcome": "진료 후 결과",
    "wearable_summary": "웨어러블 요약",
}
ASSERTION_KO = {
    "patient_experience": "본인 경험", "patient_recall_of_clinician": "의료진 말씀(본인 기억)", "clinician_record": "의무기록",
    "device_measurement": "기기 측정값", "report_reading": "판독 결과", "unconfirmed": "미확인",
}
# 사건의 대표 시점을 고르는 순서. 없는 날짜를 만들어 내지 않는다.
DATE_ORDER = ("occurred", "collected", "performed", "visit", "onset", "scheduled", "reported", "ended")


def event_id(ev: dict) -> str:
    """같은 사실이면 어느 문서에서 왔든 같은 식별자가 되도록 출처와 메모는 빼고 계산한다."""
    core = {k: ev[k] for k in ("patient_id", "type", "assertion", "dates", "data") if k in ev}
    core["institution"] = ev.get("institution", "")
    if ev.get("supersedes"):
        core["supersedes"] = sorted(ev["supersedes"])
    if ev["type"] not in ("test_result", "medication", "supplement", "allergy"):
        core["title"] = ev.get("title", "")
    return "evt-" + sha256(canonical(core))[:12]


def event_date(ev: dict) -> str | None:
    d = ev.get("dates", {})
    return next((d[k] for k in DATE_ORDER if k in d), None)


def sort_key(ev: dict):
    """날짜가 같으면 원장에 적힌 순서를 따른다(정렬이 안정적이므로 여기서는 날짜만 돌려준다)."""
    d = event_date(ev)
    if not d:
        return ("0000", "")
    try:
        return (parse_partial(d)[0], d)
    except ValueError:
        return (d, d)


def shape_errors(kind: str, body: dict) -> list[str]:
    if kind in ("source", "event"):
        return minischema.errors(body, minischema.subschema(SCHEMA, kind))
    need = ("event_id", "reason") if kind == "retract" else ("event_id", "result", "attested_by")
    out = [f"필수 항목 '{k}' 없음" for k in need if not body.get(k)]
    if kind == "attest" and body.get("result") not in ("matches_original", "does_not_match"):
        out.append("result는 matches_original 또는 does_not_match")
    return out


@dataclass
class Repo:
    """개인 저장소 하나. 환자 한 명만 담는다."""
    root: Path
    entries: list = field(default_factory=list)
    problems: list = field(default_factory=list)  # 해시 체인이나 줄 형식의 손상

    def __post_init__(self):
        self.root = Path(self.root)
        cfg = self.root / "patient.json"
        if not cfg.exists():
            raise MedwikiError(f"개인 저장소가 아닙니다(patient.json 없음): {self.root}")
        self.config = read_json(cfg)
        self.patient_id = self.config["patient_id"]
        self.path = self.root / "records/ledger.jsonl"
        self.reload()

    def reload(self):
        self.entries, self.problems = [], []
        prev = GENESIS
        lines = self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []
        for n, line in enumerate(lines, 1):
            try:
                e = json.loads(line)
                body_hash = sha256(canonical({k: v for k, v in e.items() if k != "hash"}))
                if e["hash"] != body_hash:
                    self.problems.append(f"{n}번째 줄: 내용이 바뀌었음(해시 불일치)")
                if e["prev"] != prev or e["seq"] != n:
                    self.problems.append(f"{n}번째 줄: 앞 줄과 이어지지 않음(삭제·순서 변경 의심)")
                if e["kind"] not in KINDS:
                    self.problems.append(f"{n}번째 줄: 알 수 없는 항목 종류")
                prev = e["hash"]
                self.entries.append(e)
            except (json.JSONDecodeError, KeyError, TypeError) as ex:
                self.problems.append(f"{n}번째 줄: 읽을 수 없음({ex.__class__.__name__})")

    # ---- 조회 -------------------------------------------------------------
    @property
    def head(self) -> str:
        return self.entries[-1]["hash"] if self.entries else GENESIS

    @property
    def sources(self) -> dict:
        return {e["body"]["id"]: e["body"] for e in self.entries if e["kind"] == "source"}

    @property
    def all_events(self) -> dict:
        return {e["body"]["id"]: e["body"] | {"recorded_at": e["at"], "recorded_by": e["by"]} for e in self.entries if e["kind"] == "event"}

    @property
    def retracted(self) -> dict:
        return {e["body"]["event_id"]: e["body"]["reason"] for e in self.entries if e["kind"] == "retract"}

    @property
    def attested(self) -> dict:
        return {e["body"]["event_id"]: e["body"] for e in self.entries if e["kind"] == "attest"}

    @property
    def superseded(self) -> dict:
        """이전 사건 ID -> 대체한 사건 ID. 철회된 정정은 효력이 없다."""
        gone = self.retracted
        return {old: ev["id"] for ev in self.all_events.values() if ev["id"] not in gone for old in ev.get("supersedes", [])}

    def state(self, eid: str) -> str:
        if eid in self.retracted:
            return "retracted"
        return "superseded" if eid in self.superseded else "active"

    def events(self, *types, active=True) -> list[dict]:
        gone = set(self.retracted) | set(self.superseded) if active else set()
        evs = [e for e in self.all_events.values() if e["id"] not in gone and (not types or e["type"] in types)]
        return sorted(evs, key=sort_key)

    def history(self, eid: str) -> list[dict]:
        """정정 사슬을 오래된 것부터 돌려준다."""
        evs, out, todo = self.all_events, [], [eid]
        while todo:
            cur = todo.pop(0)
            if cur in evs and evs[cur] not in out:
                out.insert(0, evs[cur])
                todo += evs[cur].get("supersedes", [])
        return out

    def originals_dir(self) -> Path:
        return Path(os.environ.get("MEDWIKI_ORIGINALS") or self.root / "originals")

    def original_file(self, source: dict) -> Path | None:
        if not source.get("ext"):
            return None
        p = self.originals_dir() / f"{source['id']}.{source['ext']}"
        return p if p.exists() else None

    # ---- 추가 -------------------------------------------------------------
    def make_entries(self, items: list[tuple[str, dict]], by: str) -> list[dict]:
        out, prev, seq, at = [], self.head, len(self.entries), now_iso()
        for kind, body in items:
            seq += 1
            e = {"seq": seq, "kind": kind, "at": at, "by": by, "body": body, "prev": prev}
            e["hash"] = prev = sha256(canonical(e))
            out.append(e)
        return out

    def preview(self, items, by="preview") -> "Repo":
        """파일에 쓰지 않고 추가 후의 상태를 만든다. 검증을 먼저 돌리기 위한 것."""
        other = object.__new__(Repo)
        other.root, other.config, other.patient_id, other.path = self.root, self.config, self.patient_id, self.path
        other.problems = list(self.problems)
        other.entries = self.entries + self.make_entries(items, by)
        return other

    def append(self, items: list[tuple[str, dict]], by: str) -> list[dict]:
        if self.problems:
            raise MedwikiError("원장이 손상되어 추가할 수 없습니다: " + "; ".join(self.problems[:3]))
        new = self.make_entries(items, by)
        old = self.path.read_text(encoding="utf-8") if self.path.exists() else ""
        if old and not old.endswith("\n"):
            old += "\n"
        write_text(self.path, old + "".join(canonical(e) + "\n" for e in new))
        self.reload()
        return new

    def git_append_only(self) -> tuple[bool | None, str]:
        """마지막 커밋의 원장이 현재 원장의 앞부분과 같은지. 확인할 수 없으면 None."""
        try:
            r = subprocess.run(["git", "-C", str(self.root), "show", "HEAD:./records/ledger.jsonl"], capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return None, "git을 실행할 수 없음"
        if r.returncode:
            return None, "비교할 이전 커밋이 없음"
        now = self.path.read_bytes() if self.path.exists() else b""
        return now.startswith(r.stdout), "이전 커밋과 비교함"


def normalize_event(ev: dict) -> dict:
    """식별자를 붙이고, 검사 항목 이름이 하나로 정해질 때만 test_key를 채운다."""
    ev = json.loads(json.dumps(ev))
    if ev.get("type") == "test_result" and isinstance(ev.get("data"), dict) and "test_key" not in ev["data"]:
        d = ev["data"]
        key = next((k for k in (units.find_test(d.get(f, "")) for f in ("name", "abbr", "name_en")) if k), None)
        if key:
            d["test_key"] = key
    ev.pop("id", None)
    try:
        ev["id"] = event_id(ev)
    except KeyError:
        ev["id"] = "evt-000000000000"  # 필수 항목이 없는 사건. 구조 검증에서 걸린다.
    return ev


def normalized_value(ev: dict) -> tuple[str, str] | None:
    """표준 단위로 바꾼 값. 바꿀 수 없으면 None(원본 값은 그대로 남는다)."""
    d = ev.get("data", {})
    if ev.get("type") != "test_result" or "value" not in d or not d.get("test_key"):
        return None
    try:
        v = units.convert(d["test_key"], d["value"], d.get("unit", ""))
    except (MedwikiError, ValueError):
        return None
    return rounded_or_none(v), units.catalog()[d["test_key"]]["unit"]


SLUG = re.compile(r"[^a-z0-9]+")


def source_id(title: str, date: str, digest: str) -> str:
    return f"src-{(date or 'nodate').replace('T', '-').replace(':', '')[:10]}-{digest[:8]}"
