import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests"), str(ROOT / "scripts")]
os.environ["MEDWIKI_NOW"] = "2026-06-15T03:00:00Z"
for k in ("MEDWIKI_ORIGINALS", "MEDWIKI_KNOWLEDGE", "MEDWIKI_PRIVATE_TERMS"):
    os.environ.pop(k, None)

import patients  # noqa: E402
from medwiki import cli, intake  # noqa: E402
from medwiki.store import Repo  # noqa: E402


def git(root, *a):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *a], capture_output=True, text=True, check=True).stdout


def make_repo(root: Path, pid: str) -> Repo:
    """생성 스크립트를 실제로 실행해 만든다."""
    subprocess.run([sys.executable, str(ROOT / "scripts/new_personal_repo.py"), "--patient-id", pid, "--out", str(root), "--wiki-repository", "example/medical-wiki"], check=True, capture_output=True)
    cfg = json.loads((root / "patient.json").read_text(encoding="utf-8"))
    cfg["consent"] = {"confirmed": True, "confirmed_on": "2026-01-02", "note": "합성 환자"}
    (root / "patient.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    git(root, "init", "-q")
    commit(root)
    return Repo(root)


def commit(root):
    git(root, "add", "-A")
    git(root, "commit", "-qm", "기록", "--allow-empty")


def add(r: Repo, batch, ok=True):
    res = intake.add(r, json.loads(json.dumps(batch)), "test")
    assert res["written"] is ok, res
    return res


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path / "r", "synthetic-p01")


@pytest.fixture
def p02(tmp_path):
    r = make_repo(tmp_path / "p02", "synthetic-p02")
    for b in (patients.P02_BASIC, patients.P02_TILT, patients.P02_BLOOD):
        add(r, b)
    return r


@pytest.fixture
def p03(tmp_path):
    r = make_repo(tmp_path / "p03", "synthetic-p03")
    add(r, patients.P03)
    return r


@pytest.fixture
def run(capsys):
    """CLI를 실제 인자로 실행하고 (종료 코드, 출력)을 돌려준다."""
    def go(r, *args):
        capsys.readouterr()
        code = cli.main((["--repo", str(r.root)] if r else []) + [str(a) for a in args])
        c = capsys.readouterr()
        return code, c.out + c.err
    return go
