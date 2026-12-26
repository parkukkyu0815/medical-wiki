#!/usr/bin/env python3
"""개인 의료기록 저장소를 만든다. 이미 있는 파일은 절대 덮어쓰지 않는다.

python3 scripts/new_personal_repo.py --patient-id <가명ID> --out <경로>
python3 scripts/new_personal_repo.py --upgrade --out <경로>     # 도구·Skill 사본만 새 판으로 교체(직접 고친 파일은 남김)
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from medwiki import __version__, wiki  # noqa: E402
from medwiki.store import Repo  # noqa: E402
from medwiki.util import now_iso, read_json, sha256, write_json  # noqa: E402

TEMPLATE = ROOT / "templates/personal-repo"
# 공용 저장소에서 복사해 오는 도구. --upgrade의 대상이 된다.
TOOLS = [("src/medwiki", "tools/medwiki"), ("skills", "skills"), ("docs/DATA_MODEL.md", "docs/DATA_MODEL.md")]
LINKS = (".claude/skills", ".agents/skills")


def git(*a, cwd=ROOT):
    r = subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def wiki_repository() -> str:
    m = re.search(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$", git("remote", "get-url", "origin"))
    return m[1] if m else ""


def tool_files():
    for src, dst in TOOLS:
        p = ROOT / src
        for f in [p] if p.is_file() else sorted(p.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                yield f, dst if p.is_file() else f"{dst}/{f.relative_to(p).as_posix()}"


def put(path, data: bytes, made, kept):
    if path.exists() or path.is_symlink():
        kept.append(path)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    made.append(path)
    return True


def create(out, pid, repository):
    made, kept = [], []
    fill = lambda b: b.replace(b"{{PATIENT_ID}}", pid.encode()).replace(b"{{WIKI_REPOSITORY}}", repository.encode())
    for f in sorted(TEMPLATE.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            put(out / f.relative_to(TEMPLATE), fill(f.read_bytes()), made, kept)
    hashes = {}
    for f, rel in tool_files():
        data = f.read_bytes()
        if put(out / rel, data, made, kept) or (out / rel).read_bytes() == data:
            hashes[rel] = sha256(data)
    for l in LINKS:
        p = out / l
        if p.exists() or p.is_symlink():
            kept.append(p)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        os.symlink("../skills", p)
        made.append(p)
    if not (out / "tools/installed.json").exists():
        write_json(out / "tools/installed.json", stamp(hashes))
        made.append(out / "tools/installed.json")
    if not (out / "wiki").exists():
        wiki.build(Repo(out))
    return made, kept


def stamp(hashes):
    return {"version": __version__, "commit": git("rev-parse", "HEAD") + ("+uncommitted" if git("status", "--porcelain", "src", "skills", "docs") else ""), "installed_at": now_iso(), "files": dict(sorted(hashes.items()))}


def upgrade(out):
    """설치할 때의 해시와 같은 파일만 바꾼다. 사용자가 고친 파일과 기록은 건드리지 않는다."""
    old = read_json(out / "tools/installed.json", {}).get("files", {})
    changed, local, hashes, now = [], [], {}, {}
    for f, rel in tool_files():
        data = f.read_bytes()
        now[rel] = 1
        p = out / rel
        cur = sha256(p.read_bytes()) if p.exists() else None
        if cur == sha256(data):
            hashes[rel] = cur
        elif cur is None or cur == old.get(rel):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            hashes[rel] = sha256(data)
            changed.append(rel)
        else:
            local.append(rel)
            hashes[rel] = old.get(rel, "")
    write_json(out / "tools/installed.json", stamp(hashes))
    return changed, local, sorted(set(old) - set(now))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--patient-id", help="실명을 알 수 없는 가명. 영문 소문자, 숫자, 하이픈 2~31자")
    ap.add_argument("--out", required=True)
    ap.add_argument("--wiki-repository", help="공용 저장소 '소유자/이름'(기본: 이 저장소의 origin)")
    ap.add_argument("--upgrade", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    if out == ROOT or ROOT in out.parents:
        sys.exit("오류: 공개 저장소 안에는 개인 저장소를 만들 수 없습니다")
    if a.upgrade:
        if not (out / "patient.json").exists():
            sys.exit("오류: 개인 저장소가 아닙니다(patient.json 없음)")
        changed, local, gone = upgrade(out)
        print(json.dumps({"updated": len(changed), "kept_local_edits": local, "no_longer_shipped": gone}, ensure_ascii=False, indent=2))
        return
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", a.patient_id or ""):
        sys.exit("오류: --patient-id는 영문 소문자, 숫자, 하이픈으로 2~31자여야 합니다. 실명은 쓰지 마세요")
    if (out / "patient.json").exists() and read_json(out / "patient.json").get("patient_id") != a.patient_id:
        sys.exit("오류: 이미 다른 환자의 저장소입니다. 한 저장소에는 한 명만 담습니다")
    repository = a.wiki_repository or wiki_repository()
    made, kept = create(out, a.patient_id, repository)
    print(f"만든 파일 {len(made)}개, 이미 있어 그대로 둔 파일 {len(kept)}개: {out}")
    for p in kept[:20]:
        print(f"  그대로 둠: {p.relative_to(out)}")
    if not repository:
        print("주의: 공용 저장소 주소를 알 수 없어 patient.json의 medical_wiki.repository를 비워 두었습니다. 직접 적어 주세요.")
    print("다음: GitHub 저장소가 Private인지 확인하고, patient.json의 consent를 채운 뒤 START_HERE.md를 따라 하세요.")


if __name__ == "__main__":
    main()
