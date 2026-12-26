"""명령줄 진입점. 개인 저장소 명령은 patient.json이 있는 폴더(또는 --repo)에서 실행한다."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from . import __version__, compare, criteria, handoff, hypothesis, intake, knowledge, match, privacy, reports, retrieve, triage, validate, wearable, wiki
from .store import Repo
from .util import FAIL, MedwikiError, overall, read_json, table, write_json, write_text


def find_repo(arg) -> Repo:
    p = Path(arg or ".").resolve()
    for d in [p, *p.parents] if not arg else [p]:
        if (d / "patient.json").exists():
            return Repo(d)
    raise MedwikiError("patient.json을 찾지 못했습니다. 개인 저장소 폴더에서 실행하거나 --repo로 지정하세요")


def out(obj):
    print(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=2))


def show_validation(res, quiet=False, limit=40):
    print(f"전체 상태: {res['overall']}  (원장 {res['ledger_head'][:12]})")
    rows = [[x["name"], x["status"] or "해당 없음", *[x["counts"][s] or "" for s in ("PASS", "WARNING", "UNVERIFIED", "HUMAN_REVIEW_REQUIRED", "FAIL")]] for x in res["layers"]]
    print(table(["계층", "상태", "통과", "주의", "미검증", "사람 확인", "실패"], rows))
    if quiet:  # CI 로그에 의료 정보가 남지 않도록 개수만 보인다
        return
    bad = [f for f in res["findings"] if f["status"] != "PASS"]
    bad.sort(key=lambda f: -("PASS", "WARNING", "UNVERIFIED", "HUMAN_REVIEW_REQUIRED", "FAIL").index(f["status"]))
    for f in bad[:limit]:
        print(f"- [{f['status']}] {validate.LAYERS.get(f['layer'], f['layer'])}: {f['message']} {f['ref']}")
    if len(bad) > limit:
        print(f"... 외 {len(bad) - limit}건")


def facts(xs) -> dict:
    d = {}
    for x in xs or []:
        k, _, v = x.partition("=")
        if v not in ("true", "false"):
            raise MedwikiError(f"--fact는 이름=true 또는 이름=false 형식입니다. 모르면 적지 마세요(미측정으로 처리): {x}")
        d[k] = v == "true"
    return d


def load_registry(r, args):
    root = getattr(args, "knowledge", None) or ("." if r is None and Path("dist/registry.json").is_file() else None)
    if root:
        return read_json(Path(root) / "dist/registry.json"), read_json(Path(root) / "dist/index.json")
    if r is None:
        raise MedwikiError("--knowledge로 공용 저장소 폴더를 지정하세요")
    docs = knowledge.cached_docs(r)
    idx = {"docs": [{**d, "review_status": d["review"]["status"], "last_checked": d["review"]["last_checked"], "markdown": f"knowledge-cache/{d['id']}.md"} for d in docs]}
    return read_json(r.root / "knowledge-cache/_registry.json", {"hospitals": [], "doctors": [], "devices": []}), idx


def build_parser():
    p = argparse.ArgumentParser(prog="medwiki", description="개인 의료기록 관리와 근거 기반 진료 준비 도구")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--repo", help="개인 저장소 폴더(기본: 현재 폴더에서 위로 찾음)")
    p.add_argument("--by", default="agent", help="기록을 넣는 주체(모델 이름 등)")
    s = p.add_subparsers(dest="cmd", required=True, metavar="명령")

    def c(name, help_, *opts):
        q = s.add_parser(name, help=help_)
        for o in opts:
            q.add_argument(*o[0], **o[1])
        return q
    o = lambda *a, **k: (a, k)
    c("status", "저장소 상태 요약")
    c("extract", "결과지에서 입력 초안 만들기", o("file"), o("--out"), o("--title"), o("--institution"),
      o("--date", action="append", default=[], help="종류=날짜. 예: collected=2026-03-05"), o("--matched", metavar="근거", help="본인 자료임을 확인한 근거. 확인했을 때만 적는다"))
    c("add", "출처와 사건 추가(검증 후)", o("--file", required=True), o("--dry-run", action="store_true"))
    c("retract", "사건 철회(기록은 남음)", o("event_id"), o("--reason", required=True))
    c("attest", "사람이 원본과 대조한 결과 기록", o("event_id"), o("--result", choices=["matches_original", "does_not_match"], required=True), o("--attested-by", required=True))
    c("validate", "13계층 검증", o("--quiet", action="store_true"), o("--json", action="store_true"), o("--strict", action="store_true", help="PASS가 아니면 실패로 끝냄"))
    c("wiki", "위키 다시 만들기", o("--check", action="store_true"))
    c("show", "사건 하나와 정정 이력", o("event_id"))
    c("summary", "전체·기간·증상 요약", o("--from", dest="start"), o("--to", dest="end"), o("--word"))
    c("compare", "검사 비교", o("--test"), o("--date"), o("--json", action="store_true"))
    c("chart", "검사 추세 그림(SVG)", o("--test", required=True), o("--out", required=True))
    c("device", "기록의 장비를 공용 장비 정보와 잇기", o("text", nargs="?", help="장비 이름. 비우면 기록에 있는 장비 모두"), o("--knowledge"))
    c("med-effect", "약 복용 전후 나란히 보기", o("name"), o("--days", type=int, default=90))
    c("ask", "질문에 필요한 기록과 지식 찾기", o("question"), o("--budget", type=int, default=30))
    c("missing", "비어 있거나 끝나지 않은 것")
    c("triage", "응급 신호 점검", o("text"))
    c("criteria", "진단 기준 대조(3값)", o("id", nargs="?"), o("--fact", action="append"), o("--asof"))
    c("prove", "Z3로 기준의 성질 증명")
    k = s.add_parser("knowledge", help="공용 지식").add_subparsers(dest="sub", required=True)
    q = k.add_parser("sync"); q.add_argument("--from", dest="src"); q.add_argument("--add", action="append", default=[]); q.add_argument("--include-draft", action="store_true")
    k.add_parser("status")
    q = k.add_parser("search"); q.add_argument("text"); q.add_argument("--knowledge")
    q = k.add_parser("show"); q.add_argument("id")
    q = k.add_parser("candidate"); q.add_argument("topic")
    q = k.add_parser("reviewed", help="재검토 항목 처리"); q.add_argument("target"); q.add_argument("--note", required=True)
    h = s.add_parser("hypothesis", help="가설").add_subparsers(dest="sub", required=True)
    q = h.add_parser("add"); q.add_argument("--file", required=True)
    q = h.add_parser("update"); q.add_argument("id"); q.add_argument("--file", required=True); q.add_argument("--reason", required=True)
    h.add_parser("list"); h.add_parser("recheck")
    c("save-analysis", "분석을 당시 판에 묶어 보존", o("--file", required=True))
    c("match", "진료과·의료진 찾기", o("question"), o("--hospital", action="append", default=[]), o("--region"), o("--limit", type=int, default=10, help="0이면 모두"), o("--knowledge"), o("--json", action="store_true"))
    c("report", "A4 한 장 진료 준비 자료", o("--purpose", required=True), o("--question", action="append", default=[]), o("--chief"), o("--hospital"), o("--test", action="append", default=[]), o("--out", default="reports"), o("--no-pdf", action="store_true"))
    c("handoff", "다른 AI로 넘길 파일 묶음", o("--question", default=""), o("--out", default="handoff"), o("--max-chars", type=int, default=60000), o("--max-files", type=int, default=6))
    c("propose", "변경안 만들기(원장은 그대로)", o("--file", required=True), o("--reason", required=True), o("--out", default="proposed-change.json"))
    c("apply", "변경안 적용", o("--file", required=True), o("--dry-run", action="store_true"))
    c("apple-health", "Apple Health 하루 요약", o("file"), o("--out", default="wearables/apple-health-daily.csv"))
    c("privacy", "민감정보 검사(작업 트리와 이력)", o("path", nargs="?", default="."), o("--history", action="store_true"))
    c("safe-query", "외부 검색어에서 개인 표현 빼기", o("text"))
    q = c("literature", "문헌 수집(공용 저장소)", o("action", choices=["collect", "retractions", "verify-quotes", "due"]), o("--kind"), o("--force", action="store_true"), o("--root", default="."), o("--first-days", type=int, default=30))
    return p


def run(a) -> int:
    if a.cmd == "triage":
        out(triage.check(a.text)); return 0
    if a.cmd == "safe-query":
        q, rm = privacy.safe_query(a.text); out({"query": q, "removed": rm}); return 0
    if a.cmd == "privacy":
        fs = privacy.scan_tree(Path(a.path)) + (privacy.scan_history(Path(a.path)) if a.history else [])
        for f in fs:
            print(f"[{f.status}] {f.message} {f.ref}")
        return 1 if any(f.status != "PASS" for f in fs) else 0
    if a.cmd == "prove":
        from . import smt
        fs = smt.prove()
        for f in fs:
            print(f"[{f.status}] {f.message}")
        return {"PASS": 0, "UNVERIFIED": 2}.get(overall(fs), 1)
    if a.cmd == "extract":
        ds = dict(x.partition("=")[::2] for x in a.date)
        if set(ds) - set(validate.DATE_KO):
            raise MedwikiError(f"--date의 종류는 {', '.join(validate.DATE_KO)} 중 하나입니다")
        d = intake.extract(a.file, a.title, a.institution, ds, a.matched)
        if a.out:
            write_json(a.out, d.pop("batch")); d["batch_file"] = a.out
        out(d); return 0
    if a.cmd == "literature":
        from .literature import Http, Library
        lib = Library(a.root)
        if a.action == "due":
            out([t["id"] for t in lib.due(a.kind, a.force)]); return 0
        http = Http()
        if a.action == "verify-quotes":
            res = lib.verify_quotes(http)
            n = {s: sum(x["status"] == s for x in res) for s in ("PASS", "FAIL", "UNVERIFIED")}
            out({"counts": n, "problems": [x for x in res if x["status"] != "PASS"]}); return 1 if n["FAIL"] else 0
        res = lib.collect(http, a.kind, a.force, a.first_days) if a.action == "collect" else lib.check_retractions(http)
        lib.save(); out(res)
        return 1 if res.get("failed") else 0
    if a.cmd == "match":
        try:
            r = find_repo(a.repo)
        except MedwikiError:
            r = None
        reg, idx = load_registry(r, a)
        if not reg["hospitals"]:
            raise MedwikiError("병원·의료진 목록을 아직 받지 않았습니다. 먼저 knowledge sync를 실행하거나 --knowledge로 공용 저장소 폴더를 지정하세요")
        m = match.match(reg, idx, a.question, a.hospital, a.region, limit=a.limit)
        out(m if a.json else match.to_markdown(m)); return 0
    if a.cmd == "device" and a.text:
        try:
            r = find_repo(a.repo)
        except MedwikiError:
            r = None
        found = knowledge.find_device(load_registry(r, a)[0], {"name": a.text})
        out(found or {"found": False, "message": "공용 장비 목록에 없습니다. 미확인으로 두고 병원이나 제조사에 확인하세요"}); return 0
    if a.cmd == "knowledge" and a.sub == "search" and a.knowledge:
        out(knowledge.search(read_json(Path(a.knowledge) / "dist/index.json"), a.text)); return 0
    if a.cmd == "criteria" and not a.id:
        out({k: v["name"] for k, v in criteria.library().items()}); return 0

    r = find_repo(a.repo)
    if a.cmd == "status":
        v = validate.run(r)
        out({"patient_id": r.patient_id, "ledger_lines": len(r.entries), "ledger_head": r.head, "active_events": len(r.events()), "overall": v["overall"], "wiki_outdated": wiki.build(r, True),
             "knowledge": knowledge.status(r), "hypotheses_to_recheck": hypothesis.recheck(r)})
    elif a.cmd == "add":
        res = intake.add(r, read_json(a.file), a.by, a.dry_run)
        if res["written"]:
            wiki.build(r)
        out(res); return 1 if res["blocked"] else 0
    elif a.cmd in ("retract", "attest"):
        if r.all_events.get(a.event_id) is None or r.state(a.event_id) != "active":
            raise MedwikiError("유효한 사건이 아닙니다")
        body = {"event_id": a.event_id, "reason": a.reason} if a.cmd == "retract" else {"event_id": a.event_id, "result": a.result, "attested_by": a.attested_by}
        r.append([(a.cmd, body)], a.by); wiki.build(r); out({"written": True, a.cmd: body})
    elif a.cmd == "validate":
        res = validate.run(r)
        out(res) if a.json else show_validation(res, a.quiet)
        return 1 if res["overall"] == FAIL or (a.strict and res["overall"] != "PASS") else 0
    elif a.cmd == "wiki":
        st = wiki.build(r, a.check)
        out({"outdated" if a.check else "updated": st}); return 1 if a.check and st else 0
    elif a.cmd == "show":
        if a.event_id not in r.all_events:
            raise MedwikiError("없는 사건입니다")
        out({"state": r.state(a.event_id), "replaced_by": r.superseded.get(a.event_id), "history": r.history(a.event_id)})
    elif a.cmd == "summary":
        out(reports.summary(r, a.start, a.end, a.word))
    elif a.cmd == "compare":
        if a.test:
            res = compare.series(r, a.test)
        else:
            res = compare.latest_vs_previous(r, a.date)
        if a.json:
            out(res)
        else:
            out(compare.pairs_table(res["pairs"]) if res["pairs"] else "비교할 이전 결과가 없습니다")
            for x in res.get("first_time", []):
                print(f"- 처음 기록된 검사: {x['test']} {x['value']} {x['unit']} ({x['in_ref']})")
            print("\n차이는 프로그램이 계산했습니다. '직접 비교 부적절'은 조건이 달라 몸의 변화로 보기 어렵다는 뜻입니다.")
    elif a.cmd == "chart":
        write_text(a.out, compare.svg(r, a.test)); out({"file": a.out})
    elif a.cmd == "device":
        out(retrieve.devices(r, r.events("test_result", "imaging_report"), load_registry(r, a)[0]))
    elif a.cmd == "med-effect":
        out(reports.med_effect(r, a.name, a.days))
    elif a.cmd == "ask":
        out(retrieve.ask(r, a.question, a.budget))
    elif a.cmd == "missing":
        out(retrieve.missing(r))
    elif a.cmd == "criteria":
        f = facts(a.fact)
        sex = next((e["data"].get("sex") for e in reversed(r.events("profile")) if e["data"].get("sex") in ("female", "male")), None)
        if sex:
            f.setdefault("female", sex == "female"); f.setdefault("male", sex == "male")
        out(criteria.report(a.id, r.events(), f, a.asof))
    elif a.cmd == "knowledge":
        if a.sub == "sync":
            res = knowledge.sync(r, a.src, a.add, a.include_draft); wiki.build(r); out(res)
            return 0 if res["status"] != "PARTIAL" else 3
        if a.sub == "status":
            out(knowledge.status(r))
        elif a.sub == "candidate":
            out(knowledge.candidate(r, a.topic))
        elif a.sub == "show":
            if not knowledge.SAFE_ID.match(a.id) or not (r.root / f"knowledge-cache/{a.id}.md").exists():
                raise MedwikiError("캐시에 없는 문서입니다. knowledge sync --add <문서번호>로 받으세요")
            out((r.root / f"knowledge-cache/{a.id}.md").read_text(encoding="utf-8"))
        elif a.sub == "reviewed":
            p = r.root / "analysis/review-queue.json"
            q, n = read_json(p, {"items": []}), 0
            for i in q["items"]:
                if i["target"] == a.target and i["status"] == "open":
                    i.update(status="done", note=a.note, by=a.by); n += 1
            write_json(p, q); wiki.build(r); out({"closed": n})
        else:
            _, idx = load_registry(r, argparse.Namespace(knowledge=None)); out(knowledge.search(idx, a.text))
    elif a.cmd == "hypothesis":
        if a.sub == "add":
            out(hypothesis.add(r, read_json(a.file), a.by)); wiki.build(r)
        elif a.sub == "update":
            out(hypothesis.update(r, a.id, read_json(a.file), a.reason, a.by)); wiki.build(r)
        elif a.sub == "list":
            out(validate.hypotheses(r))
        else:
            out(hypothesis.recheck(r))
    elif a.cmd == "save-analysis":
        out({"file": hypothesis.save_analysis(r, read_json(a.file), a.by)})
    elif a.cmd == "report":
        res = reports.write_visit(r, Path(a.out) if Path(a.out).is_absolute() else r.root / a.out, not a.no_pdf, purpose=a.purpose, questions=a.question, chief=a.chief, hospital=a.hospital, tests=a.test)
        out(res); return 1 if res["one_page"]["status"] == FAIL else 0
    elif a.cmd == "handoff":
        out(handoff.export(r, Path(a.out) if Path(a.out).is_absolute() else r.root / a.out, a.question, a.max_chars, a.max_files))
    elif a.cmd == "propose":
        ch = handoff.propose(r, read_json(a.file), a.reason, a.by); write_json(a.out, ch)
        out({"file": a.out, "events": len(ch["events"]), "sources": len(ch["sources"]), "skipped": ch["skipped"], "base": ch["base"]})
    elif a.cmd == "apply":
        res = handoff.apply(r, read_json(a.file), a.by, a.dry_run)
        if res["applied"]:
            wiki.build(r)
        out(res); return 0 if res["applied"] or (a.dry_run and not res.get("blocked") and not res["conflicts"]) or (not res.get("blocked") and not res["conflicts"]) else 1
    elif a.cmd == "apple-health":
        res = wearable.summarize(a.file)
        p = wearable.write_csv(res["rows"], Path(a.out) if Path(a.out).is_absolute() else r.root / a.out)
        out({"file": str(p), "rows": len(res["rows"]), "days": len({x["date"] for x in res["rows"]}), "skipped": res["skipped"], "ecg_records": res["ecg_records"], "note": "ECG는 개수만 셉니다. 판독은 의료진이 합니다."})
    return 0


def main(argv=None) -> int:
    try:
        return run(build_parser().parse_args(argv))
    except MedwikiError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    except KeyError as e:
        print(f"오류: 입력 파일에 필요한 항목이 없습니다: {e}", file=sys.stderr)
        return 1
