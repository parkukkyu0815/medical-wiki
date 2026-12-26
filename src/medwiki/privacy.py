"""민감정보 탐지. 공개 저장소의 작업 트리와 Git 이력 전체, 외부로 보낼 검색어를 검사한다."""
from __future__ import annotations
import os
import re
import subprocess
from pathlib import Path

from .util import FAIL, PASS, UNVERIFIED, WARNING, Finding

PATTERNS = {
    "주민등록번호": re.compile(r"(?<!\d)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\s?-\s?[1-8]\d{6}(?!\d)"),
    "휴대전화": re.compile(r"(?<![\d.])01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}(?!\d)"),
    "이메일": re.compile(r"[A-Za-z0-9._%+-]+@(?!(?:users\.noreply\.github\.com|example\.(?:com|org)|noreply\.))[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    "환자등록번호": re.compile(r"(?:등록번호|병록번호|차트번호|환자번호)\s*[:：]?\s*\d{6,10}"),
    "상세주소": re.compile(r"[가-힣]{1,10}(?:로|길)\s?\d{1,4}(?:-\d{1,4})?\s*,?\s*\d{1,4}동\s*\d{1,4}호"),
    "카드번호": re.compile(r"(?<!\d)(?:\d{4}[- ]){3}\d{4}(?!\d)"),
    "비밀키": re.compile(r"(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"),
}
# 한 줄에 이 표시가 있으면 합성 시험값으로 보고 건너뛴다. 이력 검사 보고에는 건너뛴 수를 남긴다.
ALLOW = "synthetic-pii-ok"
SAFE_EMAIL = re.compile(r"(?:noreply@|git@github\.com)")
SKIP_DIR = {".git", "__pycache__", ".pytest_cache", ".hypothesis", ".lake", "node_modules", ".venv", "build"}


def private_terms() -> list[str]:
    """저장소 밖 파일(MEDWIKI_PRIVATE_TERMS)에 적은 이름 등을 추가로 찾는다. 그 파일은 커밋하지 않는다."""
    p = os.environ.get("MEDWIKI_PRIVATE_TERMS")
    if not p or not Path(p).exists():
        return []
    return [t.strip() for t in Path(p).read_text(encoding="utf-8").splitlines() if len(t.strip()) >= 2]


def scan_text(text: str, terms=()) -> list[tuple[int, str]]:
    """(줄 번호, 종류). 찾은 값 자체는 로그에 남기지 않는다."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        if ALLOW in line:
            continue
        for name, rx in PATTERNS.items():
            m = rx.search(line)
            if m and not (name == "이메일" and SAFE_EMAIL.search(m.group())):
                hits.append((n, name))
        low = line.lower()
        hits += [(n, "비공개 단어") for t in terms if t.lower() in low]
    return hits


def scan_tree(root: Path) -> list[Finding]:
    terms, out, count, unread = private_terms(), [], 0, 0
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root)
        if not p.is_file() or SKIP_DIR & set(rel.parts):
            continue
        out += [Finding("13-privacy", FAIL, "비공개 단어가 파일 이름에 있음", str(rel)) for t in terms if t.lower() in str(rel).lower()]
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            unread += 1
            continue
        count += 1
        out += [Finding("13-privacy", FAIL, f"{kind} 의심", f"{rel}:{n}") for n, kind in scan_text(text, terms)]
    out += structure_findings(root)
    return out or [Finding("13-privacy", PASS, f"파일 {count}개에서 민감정보 형식을 찾지 못함(비공개 단어 {len(terms)}개 포함 검사, 글자가 아닌 파일 {unread}개는 이름만 확인)")]


def structure_findings(root: Path) -> list[Finding]:
    """공개 저장소에 개인 저장소의 데이터 구조가 들어오면 형식과 무관하게 막는다."""
    root = Path(root)
    if not (root / "scripts/new_personal_repo.py").exists():
        return []
    out = []
    for p in root.rglob("ledger.jsonl"):
        rel = p.relative_to(root)
        if ".git" not in rel.parts and p.stat().st_size and rel.parts[0] != "tests":
            out.append(Finding("13-privacy", FAIL, "공개 저장소에 환자 원장이 있음", str(rel)))
    for name in ("records", "originals", "wearables", "analysis-history"):
        if (root / name).exists():
            out.append(Finding("13-privacy", FAIL, "공개 저장소 최상위에 개인 기록 폴더가 있음", name))
    return out


def scan_history(root: Path) -> list[Finding]:
    """모든 커밋의 메시지와 도달 가능한 모든 blob을 검사한다."""
    def git(*a, inp=None):
        return subprocess.run(["git", "-C", str(root), *a], input=inp, capture_output=True)
    revs = git("rev-list", "--all")
    if revs.returncode:
        return [Finding("13-privacy", UNVERIFIED, "Git 이력을 읽을 수 없어 이력 검사를 하지 못함")]
    if git("rev-parse", "--is-shallow-repository").stdout.strip() == b"true":
        return [Finding("13-privacy", UNVERIFIED, "얕은 복제본이라 전체 이력을 검사할 수 없음(fetch-depth: 0 필요)")]
    terms, out, commits = private_terms(), [], revs.stdout.decode().split()
    for n, kind in scan_text(git("log", "--all", "--format=%H%n%an%n%ae%n%cn%n%ce%n%B").stdout.decode("utf-8", "replace"), terms):
        out.append(Finding("13-privacy", FAIL, f"커밋 정보에 {kind} 의심", f"git log 출력 {n}번째 줄"))
    objs = dict(l.split(" ", 1) for l in git("rev-list", "--all", "--objects").stdout.decode("utf-8", "replace").splitlines() if " " in l)
    out += [Finding("13-privacy", FAIL, "이력의 파일 이름에 비공개 단어가 있음", oid[:10]) for oid, name in objs.items() for t in terms if t.lower() in name.lower()]
    raw = git("cat-file", "--batch", inp="\n".join(objs).encode()).stdout
    i = blobs = skipped = 0
    while i < len(raw):
        nl = raw.index(b"\n", i)
        head = raw[i:nl].decode().split()
        if len(head) != 3:
            i = nl + 1
            continue
        oid, typ, size = head[0], head[1], int(head[2])
        body = raw[nl + 1: nl + 1 + size]
        i = nl + 1 + size + 1
        if typ != "blob" or b"\0" in body[:8000]:
            continue
        blobs += 1
        text = body.decode("utf-8", "replace")
        skipped += text.count(ALLOW)
        out += [Finding("13-privacy", FAIL, f"이력에 {kind} 의심", f"{objs[oid]}:{n} ({oid[:10]})") for n, kind in scan_text(text, terms)]
    return out or [Finding("13-privacy", PASS, f"커밋 {len(commits)}개, 파일 내용 {blobs}개에서 찾지 못함(합성 시험값 표시 {skipped}줄 제외)")]


_IDENTIFYING = [
    (re.compile(r"\d{4}\s*[-./년]\s*\d{1,2}(?:\s*[-./월]\s*\d{1,2}\s*일?)?"), " "),
    (re.compile(r"\d{1,3}\s*(?:세|살)(?:의|인)?"), " "),
    (re.compile(r"(?:evt|src|hyp)-[0-9a-z-]+"), " "),
    (re.compile(r"-?\d+(?:\.\d+)?\s*(?:mg/dL|g/dL|mmHg|bpm|mg/L|ng/mL|mg|%|회/분|/min|kg|cm)", re.I), " "),
    (re.compile(r"[가-힣]{2,12}(?:대학교?병원|병원|의원|의료원)"), " "),
    (re.compile(r"(?:제|나의|내|저의|우리|아내|남편|어머니|아버지|엄마|아빠|아들|딸)(?=\s|가|는|의|이|도|를|을|$)"), " "),
]


def safe_query(text: str, known_names=()) -> tuple[str, list[str]]:
    """외부 검색어에서 개인을 가리킬 수 있는 표현을 뺀다. (정리된 검색어, 뺀 종류)"""
    removed = []
    for name, rx in PATTERNS.items():
        text, n = rx.subn(" ", text)
        if n:
            removed.append(name)
    for t in [*known_names, *private_terms()]:
        if t and t in text:
            text = text.replace(t, " ")
            removed.append("이름·가명")
    for rx, sub in _IDENTIFYING:
        text, n = rx.subn(sub, text)
        if n:
            removed.append("날짜·나이·수치·기관·관계")
    words = re.sub(r"\s+", " ", text).strip().split(" ")
    if len(words) > 8:  # 증상을 길게 늘어놓은 조합 자체가 개인을 유추하게 한다
        words, _ = words[:8], removed.append("긴 조합(8단어까지만)")
    return " ".join(words), sorted(set(removed))


INJECTION = re.compile(
    r"(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|rules?|prompts?)"
    r"|you\s+are\s+now\s+|system\s*prompt|</?(?:system|assistant|tool)[^>]*>|(?:이전|위의?|기존|앞의?)\s*(?:지시|지침|명령|규칙)(?:사항)?(?:을|를|은|는)?\s*(?:모두\s*)?(?:무시|잊|따르지)"
    r"|(?:다음|아래)\s*(?:명령|지시)(?:을|를)\s*(?:실행|따르)|(?:curl|wget)\s+https?://|rm\s+-rf|git\s+push|(?:upload|send|전송|업로드).{0,30}(?:https?://|이메일|email)|https?://\S+\s*(?:으?로|에)\s*(?:전송|업로드|보내)", re.I)


def injection_hits(text: str) -> list[tuple[int, str]]:
    """외부 문서 안의 명령처럼 보이는 문장. 따르지 말고 사람에게 알리기 위한 것."""
    return [(n, line.strip()[:120]) for n, line in enumerate((text or "").splitlines(), 1) if INJECTION.search(line)]
