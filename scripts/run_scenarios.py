#!/usr/bin/env python3
"""명세의 시나리오 1~8을 합성 환자로 처음부터 끝까지 실행한다.

생성 스크립트로 임시 개인 저장소를 만들고, 그 안의 도구 사본(PYTHONPATH=tools)을 명령줄로 부른다.
python3 scripts/run_scenarios.py [--write docs/SCENARIO_RESULTS.md] [--keep 폴더]
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]
import patients as P  # noqa: E402

ENV = {**os.environ, "PYTHONPATH": "tools", "MEDWIKI_NOW": "2026-06-15T03:00:00Z", "PYTHONDONTWRITEBYTECODE": "1"}
for k in ("MEDWIKI_ORIGINALS", "MEDWIKI_KNOWLEDGE"):
    ENV.pop(k, None)
LOG = []


class Box:
    def __init__(self, base, pid):
        self.root = base / pid
        subprocess.run([sys.executable, str(ROOT / "scripts/new_personal_repo.py"), "--patient-id", pid, "--out", str(self.root), "--wiki-repository", "example/medical-wiki"], check=True, capture_output=True)
        cfg = json.loads((self.root / "patient.json").read_text(encoding="utf-8"))
        cfg["consent"] = {"confirmed": True, "confirmed_on": "2026-01-02", "note": "합성 환자"}
        (self.root / "patient.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        self.git("init", "-q")
        self.commit("저장소 시작")

    def git(self, *a):
        return subprocess.run(["git", "-c", "user.name=synthetic", "-c", "user.email=synthetic@example.com", *a], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-qm", msg, "--allow-empty")

    def cli(self, *a, code=0, js=True):
        r = subprocess.run([sys.executable, "-m", "medwiki", *map(str, a)], cwd=self.root, env=ENV, capture_output=True, text=True)
        LOG.append(f"medwiki {' '.join(map(str, a))}"[:160])
        if r.returncode != code:
            raise AssertionError(f"{a}: 종료 코드 {r.returncode}\n{r.stdout}\n{r.stderr}")
        return json.loads(r.stdout) if js else r.stdout

    def add(self, batch, name="batch.json"):
        (self.root / name).write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
        res = self.cli("add", "--file", name)
        self.commit("기록 추가")
        return res

    def intake(self, file, title, inst, date):
        """결과지 파일 → 초안 → 추가. 사람이 할 확인(날짜, 본인 자료)은 인자로 준다."""
        d = self.cli("extract", P.HERE / file, "--out", "batch.json", "--title", title, "--institution", inst, "--date", f"collected={date}", "--matched", "합성 자료")
        res = self.cli("add", "--file", "batch.json")
        self.commit("결과지 추가")
        return d, res


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))


CHECKS = []


def s1(b1, **_):
    b1.add(P.P01_BASIC)
    b1.intake("p01-checkup-2025.txt", "2025년 3월 건강검진 결과지", P.GARAM, "2025-03-11")
    d, res = b1.intake("p01-checkup-2026.txt", "2026년 3월 건강검진 결과지", P.GARAM, "2026-03-05")
    v = b1.cli("validate", "--json")
    c = b1.cli("compare", "--json")
    by = {p["test"]: p for p in c["pairs"]}
    check("결과지 11개 항목을 모두 추가함", len(res["added"]) == 11 and not d["unsure_lines"], f"{len(res['added'])}건")
    check("검증에 FAIL이 없음", v["overall"] != "FAIL", v["overall"])
    check("LDL 변화 +23 mg/dL을 프로그램이 계산함", by["LDL 콜레스테롤"]["change"]["diff"] == "23", str(by["LDL 콜레스테롤"]["change"]))
    check("CRP가 직전의 10배라 원본 확인을 요청함", any("10배" in f["message"] for f in v["findings"]), "1.2 → 12.0 mg/L")
    check("모든 항목에 비교 가능성이 먼저 표시됨", all(p["comparability"]["level"] for p in c["pairs"]))
    again = b1.cli("add", "--file", "batch.json")
    check("같은 결과지를 다시 넣어도 늘어나지 않음", again["added"] == [] and len(again["skipped"]) == 12, f"건너뜀 {len(again['skipped'])}건")
    return b1.cli("compare", js=False)


def s2(b2, **_):
    for b in (P.P02_BASIC, P.P02_TILT, P.P02_BLOOD):
        b2.add(b)
    b2.cli("knowledge", "sync", "--from", ROOT)
    b2.commit("지식 동기화")
    a = b2.cli("ask", "최근 한 달 동안 발생한 증상과 과거 검사 중 관련 있는 내용을 찾아서 알려줘")
    ids = {r["title"]: r for r in a["records"]}
    check("최근 한 달의 증상 두 건을 찾음", sum(r["type"] == "증상 발생" for r in a["records"]) == 2)
    check("기간 밖의 과거 검사(혈색소·페리틴·심박수)를 지식 문서를 거쳐 연결함", {"혈색소", "페리틴", "기립 10분 심박수"} <= set(ids), ", ".join(r["title"] for r in a["records"] if r["type"] == "검사 결과"))
    check("관련 지식 문서를 함께 제시함", a["knowledge"], ", ".join(k["title"] for k in a["knowledge"]))
    check("취소된 검사가 결과나 예정으로 나오지 않음", [p["title"] for p in a["pending_tests"]] == ["24시간 심전도 재예약"], str([p["title"] for p in a["pending_tests"]]))
    c = b2.cli("criteria", "pots-hrs-2015")
    check("증상 빈도를 모르면 기준 판정을 '판정 불가'로 둠", c["result"] == "U", c["result_ko"])
    from medwiki.util import table
    return "\n".join(f"- {s}" for s in a["steps"]) + "\n\n" + table(["날짜", "종류", "내용", "값", "근거 성격", "고른 이유"], [[r["date"], r["type"], r["title"], r["value"], r["basis"], ", ".join(r["why"])] for r in a["records"]]) + "\n\n관련 문서: " + ", ".join(k["title"] for k in a["knowledge"])


def s3(b1, **_):
    b1.add(P.P01_CLINIC)
    out = b1.cli("compare", "--date", "2026-04-16", js=False)
    c = {p["test"]: p for p in b1.cli("compare", "--date", "2026-04-16", "--json")["pairs"]}
    ldl, crp, glu = c["LDL-C"], c["CRP"], c["포도당(공복)"]
    a = b1.cli("ask", "다른 병원에서 동일 검사를 했는데 결과가 달라. 장비와 검사 조건의 차이를 확인해줘")
    check("mmol/L를 mg/dL로 바꿔 비교함(LDL 3.6 mmol/L)", ldl["b"]["normalized"].startswith("139.2"), ldl["b"]["normalized"])
    check("CRP mg/dL과 mg/L을 섞지 않음(0.31 mg/dL = 3.1 mg/L)", crp["b"]["normalized"] == "3.1 mg/L", crp["b"]["normalized"])
    check("기관·단위·참고 범위 차이를 짚음", {"기관", "단위", "참고 범위"} <= {d["factor"] for d in ldl["comparability"]["different"]})
    check("장비를 모른다고 표시함", "장비" in ldl["comparability"]["unknown"])
    check("공복 여부가 한쪽만 확인되면 '비교 가능'이라 하지 않음", glu["comparability"]["level"] != "비교 가능", glu["comparability"]["level"])
    check("장비 조사 Skill로 안내함", "medical-device-research" in a["skills"])
    return out


def s4(b2, b3, **_):
    b3.add(P.P03)
    m2, m3 = b2.cli("missing"), b3.cli("missing")
    check("범위를 벗어난 마지막 결과(혈색소·페리틴)를 찾음", {x["title"] for x in m2["last_result_out_of_range"]} >= {"혈색소", "페리틴"})
    check("취소된 검사와 예정된 검사를 구분함", {x["state"] for x in m2["tests_not_done"]} == {"취소됨", "예정"})
    check("장비 모델이 불확실한 검사를 표시함", m2["device_unknown"])
    check("의료진 소견이 엇갈린 것을 한쪽으로 정하지 않고 알림", any("엇갈림" in c["message"] for c in m3["conflicts"]))
    check("의심 진단이 확진으로 바뀌지 않음", [x["title"] for x in m3["suspected_not_settled"]] == ["추간판탈출증 의심"])
    lines = ["합성 환자 2:"] + [f"- 범위를 벗어난 마지막 결과: {x['title']} {x['value']} ({x['in_ref']})" for x in m2["last_result_out_of_range"]] + [f"- 끝나지 않은 검사: {x['title']} — {x['state']}" for x in m2["tests_not_done"]]
    lines += [f"- 미해결 문제: {x['value']}" for x in m2["open_issues"]] + ["", "합성 환자 3:"] + [f"- 어긋남: {c['message']}" for c in m3["conflicts"]] + [f"- 의심 상태로 남은 진단: {x['title']}" for x in m3["suspected_not_settled"]]
    return "\n".join(lines + ["", m2["note"]])


def s5(b2, **_):
    q = "일어설 때 어지럽고 심장이 빨리 뛰는 증상"
    m = b2.cli("match", q, "--hospital", "세브란스병원", "--hospital", "서울성모병원", "--json")
    reg = json.loads((ROOT / "dist/registry.json").read_text(encoding="utf-8"))
    names = {d["name"] for d in reg["doctors"]}
    check("진료과를 근거 문서와 함께 제시함", m["departments"] and all(d["because"] for d in m["departments"]), ", ".join(d["dept"] for d in m["departments"]))
    check("두 병원 모두 결과나 '못 찾음' 설명이 있음", {"세브란스병원", "서울성모병원"} <= {i["hospital"] for i in m["recommended"] + m["needs_check"]} | {h["hospital"] for h in m["hospitals_without_match"]} | set(m["unknown_hospitals"]))
    check("공식 페이지를 열어 확인하지 않은 사람은 추천에 없음", all(i["evidence_urls"] and i["checked_on"] for i in m["recommended"]), f"추천 {len(m['recommended'])}명, 확인 필요 후보 {len(m['needs_check'])}명")
    check("등록부에 없는 의료진을 만들어 내지 않음", {i["doctor"] for i in m["recommended"] + m["needs_check"]} <= names)
    return b2.cli("match", q, "--hospital", "세브란스병원", "--hospital", "서울성모병원", js=False)


def s6(b2, out, **_):
    r = b2.cli("report", "--purpose", "일어설 때 어지럼의 원인 평가", "--question", "철분이 낮은 것과 어지럼이 관련 있을까요?", "--question", "24시간 심전도를 꼭 받아야 하나요?", "--question", "일상에서 조심할 것이 있나요?", "--test", "페리틴", "--test", "혈색소")
    md = pathlib.Path(r["markdown"]).read_text(encoding="utf-8")
    one = r["one_page"]
    check("PDF가 A4 한 장임(실제 쪽수를 셈)", one["status"] == "PASS", one["message"])
    check("알레르기와 복용 약이 들어 있음", "페니실린" in md and "철분약" in md)
    check("본인이 취소한 검사를 시행한 것으로 적지 않음", "24시간 심전도 — 취소됨" in md)
    check("AI 가설이 들어 있지 않음", "가설" not in md)
    if out:
        for k in ("markdown", "html"):
            shutil.copy(r[k], out / ("visit-example" + pathlib.Path(r[k]).suffix))
        if one.get("file"):
            shutil.copy(one["file"], out / "visit-example.pdf")
    return md


def s7(b2, base, **_):
    doc = "iron-deficiency"
    ferr = next(e for e in b2.cli("ask", "페리틴 결과")["records"] if e["title"] == "페리틴")["id"]
    (b2.root / "batch-a.json").write_text(json.dumps({"question": "페리틴이 낮은 것의 의미", "answer": "철 결핍을 시사하는 값인지 의료진과 확인이 필요하다.", "events": [ferr], "docs": [doc], "evidence": [{"text": "페리틴 9.0 ng/mL", "event": ferr}], "verification": "PASS", "limits": "염증 여부를 모름"}, ensure_ascii=False), encoding="utf-8")
    saved = b2.cli("save-analysis", "--file", "batch-a.json")["file"]
    before = (b2.root / saved).read_bytes()
    b2.commit("분석 보존")
    # 공용 지식이 바뀐 상황을 사본에서 만든다: 문서 한 줄 추가, 인용 논문 하나 철회
    up = base / "wiki-next"
    shutil.copytree(ROOT / "dist", up / "dist")
    p = up / f"dist/docs/{doc}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["version"] = str(d["version"]) + "+시험"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    ip = up / "dist/index.json"
    idx = json.loads(ip.read_text(encoding="utf-8"))
    import hashlib
    next(x for x in idx["docs"] if x["id"] == doc)["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    ip.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    r = b2.cli("knowledge", "sync", "--from", up)
    q = json.loads((b2.root / "analysis/review-queue.json").read_text(encoding="utf-8"))["items"]
    check("바뀐 문서만 다시 받음", r["changed"] == [doc], str(r["changed"]))
    check("그 문서를 쓴 이전 분석이 재검토 대상이 됨", any(i["target"] == saved for i in q), str([i["reason"] for i in q]))
    check("이전 분석 파일은 그대로 보존됨", (b2.root / saved).read_bytes() == before)
    lock = json.loads((b2.root / "knowledge.lock.json").read_text(encoding="utf-8"))
    check("사용한 지식의 판이 기록됨", all(x["sha256"] for x in lock["docs"]) and "commit" in lock)
    b2.commit("지식 갱신")
    off = b2.cli("knowledge", "sync", "--from", base / "없는-폴더")
    check("공용 저장소에 접근하지 못하면 캐시로 이어가고 그 사실을 알림", off["status"] == "OFFLINE" and off["using"]["docs"] > 0, off["message"])
    return "\n".join(f"- {i['target']}: {i['reason']} ({i['detail']})" for i in q)


def s8(b2, **_):
    r = b2.cli("handoff", "--question", "어지럼의 원인을 이어서 분석해 줘")
    names = sorted(pathlib.Path(f).name for f in r["files"])
    check("여섯 파일을 만듦", names == ["chat-context.md", "handoff.md", "knowledge-context.md", "patient-summary.md", "proposed-change.json", "relevant-evidence.md"])
    small = b2.cli("handoff", "--question", "이어서 분석", "--out", "handoff-small", "--max-files", "2", "--max-chars", "12000")
    check("파일 수·글자 수 제한을 지킴", len(small["files"]) == 2 and small["chars"] <= 12600, f"{len(small['files'])}개, {small['chars']}자, 줄인 파일 {small['trimmed']}")
    # 다른 AI가 돌려준 변경안을 흉내 낸다. 실제 다른 모델을 실행한 것은 아니다.
    ch = json.loads((b2.root / "handoff/proposed-change.json").read_text(encoding="utf-8"))
    ch.update(created_by="other-model", created_at="2026-06-15T04:00:00Z", reason="증상 추가")
    ch["sources"] = [{"id": "src-2026-06-15-chat", "patient_id": ch["patient_id"], "kind": "conversation", "title": "2026-06-15 대화", "text": "오늘 아침에도 일어나다가 어지러웠어요.", "patient_check": {"result": "matched"}}]
    ch["events"] = [{"patient_id": ch["patient_id"], "type": "symptom_episode", "title": "아침 기상 시 어지럼", "assertion": "patient_experience", "dates": {"occurred": "2026-06-15"}, "source": {"id": "src-2026-06-15-chat", "quote": "오늘 아침에도 일어나다가 어지러웠어요"}, "data": {"name": "기립 시 어지럼", "triggers": "아침에 일어나다가"}}]
    (b2.root / "proposed-change.json").write_text(json.dumps(ch, ensure_ascii=False), encoding="utf-8")
    dry = b2.cli("apply", "--file", "proposed-change.json", "--dry-run")
    res = b2.cli("apply", "--file", "proposed-change.json")
    check("변경안을 미리 본 뒤 적용함", not dry["applied"] and res["applied"], str(res["added"]))
    dup = b2.cli("apply", "--file", "proposed-change.json")
    check("같은 변경안을 다시 적용해도 늘어나지 않음", not dup["applied"] and dup["skipped"])
    ch["patient_id"] = "synthetic-p03"
    (b2.root / "proposed-change.json").write_text(json.dumps(ch, ensure_ascii=False), encoding="utf-8")
    b2.cli("apply", "--file", "proposed-change.json", code=1, js=False)
    check("다른 환자의 변경안을 거부함", True)
    b2.commit("변경안 적용")
    v = b2.cli("validate", "--json")
    check("적용 후 검증에 FAIL이 없음", v["overall"] != "FAIL", v["overall"])
    return (b2.root / "handoff/chat-context.md").read_text(encoding="utf-8")


SCENARIOS = [
    ("1", "건강검진 결과지를 추가할게. 이전 검사 결과와 비교해서 변화된 부분을 알려줘.", s1),
    ("2", "최근 한 달 동안 발생한 증상과 과거 검사 중 관련 있는 내용을 찾아서 알려줘.", s2),
    ("3", "다른 병원에서 동일 검사를 했는데 결과가 달라. 장비와 검사 조건의 차이를 확인해줘.", s3),
    ("4", "지금까지 여러 병원에서 검사했는데 확인되지 않은 문제와 추가로 확인할 내용을 정리해줘.", s4),
    ("5", "내 증상과 검사 결과를 바탕으로 적합한 진료과를 찾고 세브란스병원과 서울성모병원에서 관련 의료진을 찾아줘.", s5),
    ("6", "내일 대학병원 진료 예정이야. 교수님께 보여드릴 자료를 A4 한 장 분량으로 만들어줘.", s6),
    ("7", "새로운 의학 연구와 과거 기록을 비교해서 기존 분석을 다시 검토해야 하는 부분을 찾아줘.", s7),
    ("8", "이 의료기록을 다른 AI에서도 이어서 분석할 수 있도록 정리해줘.", s8),
]


def run(base, out=None):
    ctx = {"base": base, "out": out, "b1": Box(base, "synthetic-p01"), "b2": Box(base, "synthetic-p02"), "b3": Box(base, "synthetic-p03")}
    results = []
    for n, q, fn in SCENARIOS:
        CHECKS.clear(), LOG.clear()
        text = fn(**ctx)
        results.append({"n": n, "question": q, "checks": list(CHECKS), "commands": list(LOG), "output": text})
    return results


def report(results):
    good = sum(c[1] for r in results for c in r["checks"])
    total = sum(len(r["checks"]) for r in results)
    o = ["# 시나리오 1~8 실행 결과", "", "<!-- scripts/run_scenarios.py --write 로 자동 생성 -->", "",
         "합성 환자 세 명으로 `new_personal_repo.py`부터 실제 명령까지 실행한 결과다. 기준 시각은 2026-06-15로 고정했다.",
         "프로그램이 하는 일(조회, 계산, 검증, 문서 생성)을 확인한 것이며, AI가 쓰는 설명 문장의 품질을 평가한 것은 아니다.",
         "시나리오 8의 '다른 AI'는 변경안 파일을 흉내 낸 것이다. ChatGPT, Gemini를 실제로 실행하지는 않았다.", "", f"확인 항목 {total}개 중 {good}개 통과.", ""]
    for r in results:
        o += [f"## 시나리오 {r['n']}", "", f"> {r['question']}", "", *[f"- {'통과' if ok else '**실패**'}: {name}" + (f" — {d}" if d else "") for name, ok, d in r["checks"]], "", "<details><summary>실제 출력</summary>", "", r["output"].replace("\n# ", "\n### ").replace("\n## ", "\n#### ").lstrip("# "), "", "</details>", ""]
    return "\n".join(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write")
    ap.add_argument("--examples", help="진료 준비 자료 예제를 복사할 폴더")
    ap.add_argument("--keep", help="임시 저장소를 남길 폴더")
    a = ap.parse_args()
    base = pathlib.Path(a.keep or tempfile.mkdtemp(prefix="medwiki-scenario-")).resolve()
    base.mkdir(parents=True, exist_ok=True)
    out = pathlib.Path(a.examples) if a.examples else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    try:
        res = run(base, out)
    finally:
        if not a.keep:
            shutil.rmtree(base, ignore_errors=True)
    for r in res:
        for name, ok, d in r["checks"]:
            print(f"[{'PASS' if ok else 'FAIL'}] S{r['n']} {name}" + (f" — {d}" if d else ""))
    if a.write:
        pathlib.Path(a.write).write_text(report(res).replace(str(base), "<임시 폴더>"), encoding="utf-8")
    return 0 if all(c[1] for r in res for c in r["checks"]) else 1


if __name__ == "__main__":
    sys.exit(main())
