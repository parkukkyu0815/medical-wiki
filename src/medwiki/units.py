"""단위 변환. 모든 계산은 Decimal이며, 등록되지 않은 변환은 거부한다."""
from __future__ import annotations
from decimal import Decimal, InvalidOperation
import re
from .util import DATA, MedwikiError, read_json

_CATALOG = None
# 표기만 다르고 뜻이 같은 단위 -> UCUM 표기
ALIASES = {
    "㎎/㎗": "mg/dL", "mg/dl": "mg/dL", "MG/DL": "mg/dL", "g/dl": "g/dL", "㎎/ℓ": "mg/L", "mg/l": "mg/L",
    "mmol/l": "mmol/L", "umol/L": "umol/L", "μmol/L": "umol/L", "µmol/L": "umol/L", "ug/L": "ug/L",
    "μg/L": "ug/L", "µg/L": "ug/L", "μg/dL": "ug/dL", "µg/dL": "ug/dL", "ng/ml": "ng/mL", "pg/ml": "pg/mL",
    "μIU/mL": "uIU/mL", "µIU/mL": "uIU/mL", "uIU/ml": "uIU/mL", "mIU/L": "mIU/L", "IU/L": "U/L", "U/l": "U/L",
    "mEq/L": "meq/L", "mEq/l": "meq/L", "mmHg": "mm[Hg]", "mm Hg": "mm[Hg]", "㎜Hg": "mm[Hg]", "bpm": "/min", "회/분": "/min",
    "beats/min": "/min", "kg/m2": "kg/m2", "kg/m²": "kg/m2", "㎏/㎡": "kg/m2",
    "mL/min/1.73m2": "mL/min/{1.73_m2}", "mL/min/1.73m²": "mL/min/{1.73_m2}", "ml/min/1.73m2": "mL/min/{1.73_m2}",
    "10^3/uL": "10*3/uL", "10³/μL": "10*3/uL", "x10^3/uL": "10*3/uL", "K/uL": "10*3/uL", "천/μL": "10*3/uL", "/μL": "/uL", "/µL": "/uL", "개/μL": "/uL", "/㎕": "/uL", "10^9/L": "10*9/L",
    "회/시간": "/h", "events/h": "/h", "℃": "Cel", "°C": "Cel", "초": "s", "sec": "s", "m/sec": "m/s",
}


def catalog() -> dict:
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = {t["key"]: t for t in read_json(DATA / "tests.json")["tests"]}
    return _CATALOG


def ucum(unit: str) -> str:
    u = (unit or "").strip()
    return ALIASES.get(u, u)


def to_decimal(text) -> Decimal:
    """'1,234.5' 허용. 소수점/천단위가 모호하거나 숫자가 아니면 ValueError."""
    s = str(text).strip()
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    if not re.fullmatch(r"-?\d+(\.\d+)?", s):
        raise ValueError(f"숫자로 해석할 수 없음: {text!r}")
    try:
        return Decimal(s)
    except InvalidOperation as e:  # pragma: no cover - 위 정규식이 먼저 거른다
        raise ValueError(str(e)) from e


def convert(test_key: str, value, unit: str, target: str | None = None) -> Decimal:
    """검사 항목별로 등록된 변환만 수행한다. 다른 검사의 계수를 빌려 쓰지 않는다."""
    t = catalog().get(test_key)
    if not t:
        raise MedwikiError(f"등록되지 않은 검사 항목: {test_key}")
    src, dst = ucum(unit), ucum(target or t["unit"])
    table_ = t["units"]
    for u in (src, dst):
        if u not in table_:
            raise MedwikiError(f"{test_key}: 허용되지 않은 단위 '{u or '(없음)'}' (허용: {', '.join(table_)})")
    v = to_decimal(value)
    if src == dst:
        return v
    a, b = table_[src], table_[dst]
    base = v * Decimal(a["factor"]) + Decimal(a.get("offset", "0"))
    return (base - Decimal(b.get("offset", "0"))) / Decimal(b["factor"])


def rounded(d: Decimal, places: int = 4) -> str:
    q = d.quantize(Decimal(1).scaleb(-places)).normalize()
    return format(q, "f")


def find_test(name: str):
    """검사명/약어/동의어로 항목을 찾는다. 하나로 정해지지 않으면 None(추측 금지)."""
    key = re.sub(r"[\s\-_()]", "", name or "").lower()
    if not key:
        return None
    hits = set()
    for t in catalog().values():
        names = [t["key"], t["ko"], t["en"], t.get("abbr", "")] + t.get("synonyms", [])
        if key in {re.sub(r"[\s\-_()]", "", n).lower() for n in names if n}:
            hits.add(t["key"])
    return hits.pop() if len(hits) == 1 else None
