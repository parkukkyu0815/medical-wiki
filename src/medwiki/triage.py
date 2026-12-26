"""응급 신호 규칙. 놓치지 않는 쪽으로 넓게 잡으며, '해당 없음'을 안전하다고 말하지 않는다."""
from __future__ import annotations
import re

from .util import DATA, read_json

NEG = re.compile(r"(?:없|않|아니|안\s?했|사라)")
ORDER = {"emergency": 2, "urgent": 1}
ADVICE = {
    "emergency": "지금 이런 증상이 있으면 기록 정리를 멈추고 119에 전화하거나 가까운 응급실로 가세요.",
    "urgent": "아직 진료를 받지 않았다면 미루지 말고 의료기관에 연락하세요. 심해지면 119에 전화하세요.",
    None: "등록된 응급 신호와 겹치는 표현을 찾지 못했습니다. 안전하다는 뜻은 아닙니다. 심하거나 갑작스러우면 119에 전화하세요.",
}


def _clauses(text: str):
    """부정 표현이 다른 증상까지 지우지 않게 짧은 구절로 나눈다."""
    return [c for c in re.split(r"[.,;!?\n]|(?<=고)\s(?!싶)|(?<=지만)\s|(?<=는데)\s", text or "") if c.strip()]


def check(text: str) -> dict:
    pos = "|".join(re.sub(r"\s+", "", c) for c in _clauses(text) if not NEG.search(c) or re.search(r"(?:소변|대변|말|숨|보이).{0,6}(?:안|못|않)|멈추지|살고\s*싶지", c))
    hits = []
    for r in read_json(DATA / "redflags.json")["rules"]:
        if all(any(w in pos for w in group) for group in r["all"]) and (not r.get("any") or any(w in pos for w in r["any"])):
            hits.append({"id": r["id"], "level": r["level"], "message": r["message"]})
    level = max((h["level"] for h in hits), key=ORDER.get, default=None)
    return {"level": level or "none_detected", "hits": hits, "advice": ADVICE[level], "note": "규칙 기반 점검이며 진단이 아닙니다."}
