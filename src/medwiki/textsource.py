"""원본 문서에서 글자를 뽑아 추출값과 대조한다. 도구가 없거나 원본이 없으면 이유를 돌려주고 통과시키지 않는다."""
from __future__ import annotations
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

from . import units
from .util import parse_partial

IMAGE = {"png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp", "heic"}
NUM = re.compile(r"(?<![\d.,])-?\d+(?:,\d{3})*(?:\.\d+)?(?![\d]|[.,]\d)")


def squash(s: str) -> str:
    """전각/호환 문자와 공백 차이를 없앤다. 숫자와 글자는 바꾸지 않는다."""
    s = unicodedata.normalize("NFKC", s or "").replace("μ", "µ").replace("µ", "u")
    return re.sub(r"\s+", "", s)


def pages_of(path: Path) -> tuple[list[str] | None, str, bool]:
    """(쪽별 텍스트, 방법 또는 실패 이유, 글자가 신뢰 가능한지). OCR 결과는 신뢰 불가로 표시한다."""
    ext = path.suffix.lower().lstrip(".")
    if ext in ("txt", "md", "csv"):
        return path.read_text(encoding="utf-8", errors="replace").split("\f"), "텍스트 파일", True
    if ext == "pdf":
        if not shutil.which("pdftotext"):
            return None, "pdftotext가 없어 PDF 글자를 읽지 못함", False
        r = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, timeout=120)
        pages = r.stdout.decode("utf-8", "replace").split("\f")
        if r.returncode or not squash("".join(pages)):
            return None, "PDF에 글자 층이 없음(스캔본으로 보임)", False
        return pages[:-1] if len(pages) > 1 and not pages[-1].strip() else pages, "PDF 글자 층", True
    if ext in IMAGE:
        if not shutil.which("tesseract"):
            return None, "이미지이며 OCR 도구가 없음", False
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
        r = subprocess.run(["tesseract", str(path), "-", "-l", "kor+eng" if "kor" in langs else "eng"], capture_output=True, timeout=180)
        return [r.stdout.decode("utf-8", "replace")], "OCR", False
    return None, f"글자를 읽을 수 없는 형식({ext})", False


def numbers(text: str) -> set[str]:
    return {m.group().replace(",", "") for m in NUM.finditer(unicodedata.normalize("NFKC", text or ""))}


def number_in(value: str, text: str) -> bool:
    """소수점 표기까지 같은 숫자가 있어야 한다. 12.0과 120은 물론 12.0과 12도 구분한다."""
    return str(value).replace(",", "") in numbers(text)


def unit_in(unit: str, text: str) -> bool:
    """단위가 원문에 독립된 표기로 있는지. mg/L과 mg/dL을 구분한다."""
    want = units.ucum(unit)
    for tok in re.split(r"[\s,;()\[\]|~]+", unicodedata.normalize("NFC", text or "")):
        t = tok.strip(":")
        if t and (units.ucum(t) == want or squash(t) == squash(unit)):
            return True
        # '12.0mg/L'처럼 붙은 경우
        m = re.fullmatch(r"-?[\d.,]+(\D.*)", t)
        if m and units.ucum(m[1]) == want:
            return True
    # 단위 표기 자체에 공백이나 괄호가 든 경우
    forms = [unit] + [k for k, v in units.ALIASES.items() if v == want] + [want]
    return any(re.search(r"(?<![A-Za-z가-힣/])" + re.escape(f) + r"(?![A-Za-z0-9/])", text or "") for f in forms if f)


def date_in(date: str, text: str) -> bool:
    """문서에 그 날짜가 흔한 한국식 표기 중 하나로 적혀 있는지."""
    try:
        start, _ = parse_partial(date)
    except ValueError:
        return False
    y, m, d = start.split("-")
    s = unicodedata.normalize("NFKC", text or "")
    sep = r"\s*[-./년]\s*"
    if len(date) == 4:
        return y in s
    if len(date) == 7:
        return bool(re.search(rf"{y}{sep}0?{int(m)}(?!\d)", s))
    return bool(re.search(rf"(?:{y}|(?<!\d){y[2:]}){sep}0?{int(m)}\s*[-./월]\s*0?{int(d)}(?!\d)", s)) or f"{y}{m}{d}" in s
