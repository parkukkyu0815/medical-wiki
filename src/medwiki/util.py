"""공통 유틸리티: JSON 입출력, 정규 해시, 부분 날짜, 검증 상태."""
from __future__ import annotations
import calendar
import hashlib
import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

PASS, FAIL, WARNING = "PASS", "FAIL", "WARNING"
UNVERIFIED, HUMAN = "UNVERIFIED", "HUMAN_REVIEW_REQUIRED"
STATUSES = (PASS, WARNING, UNVERIFIED, HUMAN, FAIL)  # 뒤로 갈수록 심각
DATA = Path(__file__).parent / "data"


class MedwikiError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류."""


@dataclass
class Finding:
    layer: str
    status: str
    message: str
    ref: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def overall(findings) -> str:
    """가장 심각한 상태. 검사 결과가 하나도 없으면 통과가 아니라 미검증이다."""
    worst = max((STATUSES.index(f.status) for f in findings), default=None)
    return UNVERIFIED if worst is None else STATUSES[worst]


def now_iso() -> str:
    """현재 UTC 시각. 재현 가능한 실행을 위해 MEDWIKI_NOW로 고정할 수 있다."""
    return os.environ.get("MEDWIKI_NOW") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today() -> str:
    """한국 날짜. UTC로 계산하면 오전 9시 전에 넣은 '오늘' 기록이 미래로 잘못 걸린다."""
    t = datetime.fromisoformat(now_iso().replace("Z", "+00:00"))
    return t.astimezone(timezone(timedelta(hours=9))).date().isoformat()


def canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(data) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        if default is not None:
            return default
        raise MedwikiError(f"파일이 없습니다: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise MedwikiError(f"JSON 형식 오류: {path} ({e})") from e


def write_text(path, text: str) -> Path:
    """임시 파일에 쓴 뒤 교체하여 중단되어도 파일이 반만 쓰이지 않게 한다."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def write_json(path, obj) -> Path:
    return write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


_DATE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?(Z|[+-]\d{2}:\d{2})?)?)?)?$", re.ASCII)


def parse_partial(value: str):
    """'2026', '2026-03', '2026-03-05', '2026-03-05T09:10' -> (시작, 끝) 날짜 문자열.

    존재하지 않는 날짜(예: 2월 30일)는 ValueError. 임의로 보정하지 않는다.
    """
    m = _DATE.match(value or "")
    if not m:
        raise ValueError(f"날짜 형식이 아님: {value!r}")
    y, mo, d = int(m[1]), m[2] and int(m[2]), m[3] and int(m[3])
    if y < 1880:
        raise ValueError(f"연도가 범위를 벗어남: {value}")
    if mo is not None and not 1 <= mo <= 12:
        raise ValueError(f"존재하지 않는 월: {value}")
    if d is not None and not 1 <= d <= calendar.monthrange(y, mo)[1]:
        raise ValueError(f"존재하지 않는 날짜: {value}")
    if m[4] and (int(m[4]) > 23 or int(m[5]) > 59 or int(m[6] or 0) > 59):
        raise ValueError(f"존재하지 않는 시각: {value}")
    if mo is None:
        return f"{y:04d}-01-01", f"{y:04d}-12-31"
    if d is None:
        return f"{y:04d}-{mo:02d}-01", f"{y:04d}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}"
    return value[:10], value[:10]


def precision_of(value: str) -> str:
    return {4: "year", 7: "month", 10: "day"}.get(len(value), "minute")


def rounded_or_none(d, places: int = 4):
    """표시용 반올림. 계산은 항상 Decimal 원값으로 한다."""
    if d is None:
        return None
    from decimal import Decimal
    return format(d.quantize(Decimal(1).scaleb(-places)).normalize(), "f")


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def md_escape(s) -> str:
    return norm_text(str(s if s is not None else "")).replace("|", "\\|")


def table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(md_escape(c) for c in r) + " |" for r in rows]
    return "\n".join(out)
