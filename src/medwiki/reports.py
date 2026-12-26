"""사람이 읽을 보고서. 의료진에게 보이는 자료에는 사실만 넣고 AI 가설은 넣지 않는다."""
from __future__ import annotations
import glob
import re
import shutil
import subprocess
from html import escape
from pathlib import Path

from . import compare, retrieve
from .store import ASSERTION_KO, Repo, event_date
from .util import MedwikiError, parse_partial, read_json, table, today, write_text
from .wiki import describe, when
from .validate import med_status, order_status, run

LIMITS = {"증상": 5, "검사": 10, "과거력": 6, "약": 8, "미확인": 5, "질문": 5, "경과": 5, "소견": 4}


def _cut(xs, n):
    return xs[:n], max(0, len(xs) - n)


def visit(r: Repo, purpose: str, questions=(), chief=None, hospital=None, tests=(), shrink=1.0) -> dict:
    """A4 한 장. 줄 수를 제한하고, 줄인 것은 몇 건인지 밝힌다."""
    from . import units
    # 안전에 직접 닿는 약·과거력·알레르기와 질문은 자동으로 줄이지 않는다
    limits = {k: n if k in ("약", "과거력", "질문") else max(2, int(n * shrink)) for k, n in LIMITS.items()}
    active = r.events()
    sym = [e for e in reversed(r.events("symptom", "symptom_episode")) if e["data"].get("status") != "absent"]
    names: dict = {}
    for e in sym:
        names.setdefault(e["data"]["name"], []).append(e)
    symptoms, more_s = _cut(list(names.items()), limits["증상"])
    chief = chief or (symptoms[0][0] if symptoms else "기록된 증상 없음")
    course, more_c = _cut([e for e in sym], limits["경과"])
    want = {units.find_test(t) or t for t in tests}
    last: dict = {}
    for e in compare.results(r):
        last.setdefault(compare.group(e), []).append(e)
    rank = lambda kv: (0 if kv[0][0] in want else 1, 0 if compare.in_ref(kv[1][-1]) in ("범위 위", "범위 아래") else 1, "" if not event_date(kv[1][-1]) else "".join(chr(255 - ord(c)) for c in event_date(kv[1][-1])))
    labs, more_l = _cut(sorted(last.items(), key=rank), limits["검사"])
    said, more_d = _cut(list(reversed(r.events("clinician_statement"))), limits["소견"])
    img, more_i = _cut(list(reversed(r.events("imaging_report"))), 3)
    past, more_p = _cut(r.events("condition", "procedure", "hospitalization"), limits["과거력"])
    meds, more_m = _cut([m["last"] for m in med_status(r).values() if m["active"]], limits["약"])
    allergy = r.events("allergy", "adverse_reaction")
    ms = retrieve.missing(r)
    open_, more_o = _cut([x["value"] for x in ms["open_issues"]] + [f"{r.all_events[x['id']]['data']['name']} — {x['state']} ({x['date']})" for x in ms["tests_not_done"]] + [c["message"] for c in ms["conflicts"]], limits["미확인"])
    qs, more_q = _cut(list(questions) or [x["value"] for x in ms["open_issues"]], limits["질문"])
    prof = next(iter(r.events("profile")[-1:]), {"data": {}})["data"]
    sexes = {"female": "여", "male": "남"}
    checks = run(r)
    orig = next(x for x in checks["layers"] if x["layer"] == "03-original")
    used = [e["id"] for _, es in labs for e in es[-2:]]
    bad = {f["ref"]: f["status"] for f in checks["findings"] if f["layer"] in ("03-original", "04-numeric") and f["status"] != "PASS"}
    rows = []
    for _, es in labs:
        e = es[-1]
        d, prev = e["data"], es[-2] if len(es) > 1 else None
        mark = "*" if e["id"] in bad else ""
        prevt = ""
        if prev:
            c = compare.comparability(prev, e)["level"]
            prevt = f"{prev['data'].get('comparator', '')}{prev['data'].get('value', prev['data'].get('value_text', ''))} {prev['data'].get('unit', '')} ({when(prev)})" + (" 조건 다름" if c == "직접 비교 부적절" else "")
        ref = d.get("ref") or {}
        rows.append([d["name"] + mark, f"{d.get('comparator', '')}{d.get('value', d.get('value_text', ''))} {d.get('unit', '')}", ref.get("text") or "~".join(x for x in (ref.get("low", ""), ref.get("high", "")) if x) or "-", compare.in_ref(e), when(e), e.get("institution", "-"), prevt or "-"])
    return {
        "title": "진료 준비 요약", "date": today(), "patient": r.patient_id, "age_sex": " / ".join(x for x in (f"{prof['birth_year']}년생" if prof.get("birth_year") else "", sexes.get(prof.get("sex"), "")) if x) or "미기재",
        "hospital": hospital, "purpose": purpose, "chief": chief,
        "symptoms": [f"{n}: {len(es)}회 기록, 최근 {when(es[0])}" + (f", 강도 {es[0]['data']['severity_0_10']}/10" if "severity_0_10" in es[0]["data"] else "") + (f", {es[0]['data']['triggers']}" if es[0]["data"].get("triggers") else "") for n, es in symptoms],
        "course": [f"{when(e)} {describe(e)}" for e in reversed(course)], "labs": rows, "imaging": [f"{when(e)} {describe(e)} ({e.get('institution', '기관 미기재')})" for e in img],
        "said": [f"{when(e)} {e.get('institution', '기관 미기재')}: {describe(e)} ({ASSERTION_KO[e['assertion']]})" for e in said],
        "past": [f"{describe(e)} ({when(e)}, {ASSERTION_KO[e['assertion']]})" for e in past], "meds": [describe(e).replace(" — 시작", "").replace(" — 복용 중", "").replace(" — 재개", "") + f" ({when(e)}부터)" for e in meds],
        "allergy": [describe(e) for e in allergy] or ["기록 없음(없다는 뜻이 아니라 확인되지 않음)"], "open": open_, "questions": qs,
        "omitted": {k: v for k, v in {"증상": more_s, "경과": more_c, "검사": more_l, "영상": more_i, "소견": more_d, "과거력": more_p, "약": more_m, "미확인": more_o, "질문": more_q}.items() if v},
        "unverified": sum(1 for i in used if bad.get(i)), "original_status": orig["status"], "events": len(active), "ledger": r.head[:12],
    }


SECTIONS = [("가장 불편한 증상 (본인 경험)", "symptoms"), ("발생과 변화 (본인 경험)", "course"), ("LABS", "labs"), ("영상 판독 (기록)", "imaging"), ("다른 병원 의료진 소견", "said"), ("과거력", "past"), ("복용 약", "meds"), ("알레르기·부작용", "allergy"), ("아직 확인되지 않은 것", "open"), ("이번 진료에서 여쭙고 싶은 것", "questions")]
LAB_HEAD = ["검사", "최근 값", "참고 범위", "범위 대비", "날짜", "기관", "이전 값"]


def _foot(v):
    o = "내원자가 직접 정리한 자료입니다. 진단이나 의료진 소견이 아닙니다."
    if v["unverified"]:
        o += f" *표시 {v['unverified']}건은 원본 결과지와의 대조가 끝나지 않았습니다."
    if v["omitted"]:
        o += " 지면상 줄인 항목: " + ", ".join(f"{k} {n}건" for k, n in v["omitted"].items()) + "."
    return o


def visit_md(v: dict) -> str:
    o = [f"# {v['title']}", "", f"작성일 {v['date']} · {v['age_sex']} · 식별 {v['patient']}" + (f" · {v['hospital']}" if v["hospital"] else ""), "", f"**내원 목적:** {v['purpose']}", "", f"**가장 불편한 점:** {v['chief']}", ""]
    for t, k in SECTIONS:
        if k == "labs":
            o += ["## 주요 검사 결과 (측정값)", "", table(LAB_HEAD, v["labs"]) if v["labs"] else "기록 없음", ""]
        elif v[k] or k in ("past", "meds"):
            o += [f"## {t}", ""] + [f"- {x}" for x in v[k] or ["기록 없음"]] + [""]
    return "\n".join(o + [_foot(v), ""])


CSS = """@page{size:A4;margin:11mm 12mm}*{box-sizing:border-box}body{font-family:'Noto Sans KR','NanumGothic','Apple SD Gothic Neo','Malgun Gothic',sans-serif;font-size:9.2pt;line-height:1.36;color:#111;margin:0;word-break:keep-all;overflow-wrap:anywhere}
h1{font-size:15pt;margin:0 0 1mm}h2{font-size:9.8pt;margin:2.4mm 0 .8mm;padding-bottom:.4mm;border-bottom:.35mm solid #1f3a5f;color:#1f3a5f}p{margin:0 0 1mm}ul{margin:0;padding-left:4.2mm}li{margin:0}
.meta{color:#444}.key{background:#eef3f9;padding:1.4mm 2mm;margin:1.4mm 0}table{width:100%;border-collapse:collapse;font-size:8.3pt}th,td{border:.2mm solid #b8c0cc;padding:.5mm 1.1mm;text-align:left}th{background:#f1f4f8}td.out{font-weight:700}
.two{display:grid;grid-template-columns:1fr 1fr;gap:0 5mm}.foot{margin-top:2.4mm;font-size:7.8pt;color:#555;border-top:.2mm solid #b8c0cc;padding-top:1mm}@media screen{body{max-width:186mm;margin:8mm auto;padding:0 4mm}}@media screen and (max-width:640px){.two{display:block}.wrap{overflow-x:auto}}"""


def visit_html(v: dict) -> str:
    E = escape
    ul = lambda xs: "<ul>" + "".join(f"<li>{E(x)}</li>" for x in xs or ["기록 없음"]) + "</ul>"
    sec = lambda t, k: f"<section><h2>{E(t)}</h2>{ul(v[k])}</section>" if v[k] or k in ("past", "meds") else ""
    rows = "".join("<tr>" + "".join(f"<td{' class=out' if c in ('범위 위', '범위 아래') else ''}>{E(str(c))}</td>" for c in row) + "</tr>" for row in v["labs"])
    labs = f"<div class=wrap><table><tr>{''.join(f'<th>{h}</th>' for h in LAB_HEAD)}</tr>{rows}</table></div>" if rows else "<p>기록 없음</p>"
    t = dict((k, n) for n, k in SECTIONS)
    return (f"<!DOCTYPE html><html lang=ko><head><meta charset=utf-8><meta name=viewport content='width=device-width'><title>{E(v['title'])}</title><style>{CSS}</style></head><body><h1>{E(v['title'])}</h1>"
            f"<p class=meta>작성일 {v['date']} · {E(v['age_sex'])} · 식별 {E(v['patient'])}{' · ' + E(v['hospital']) if v['hospital'] else ''}</p><div class=key><b>내원 목적</b> {E(v['purpose'])}<br><b>가장 불편한 점</b> {E(v['chief'])}</div>"
            f"<div class=two>{sec(t['symptoms'], 'symptoms')}{sec(t['course'], 'course')}</div><h2>주요 검사 결과 (측정값)</h2>{labs}{sec(t['imaging'], 'imaging')}{sec(t['said'], 'said')}"
            f"<div class=two>{sec(t['past'], 'past')}{sec(t['meds'], 'meds')}{sec(t['allergy'], 'allergy')}{sec(t['open'], 'open')}</div>{sec(t['questions'], 'questions')}<p class=foot>{E(_foot(v))}</p></body></html>\n")


def chromium() -> str | None:
    for n in ("chromium", "chromium-browser", "google-chrome"):
        if shutil.which(n):
            return shutil.which(n)
    return next(iter([p for p in ("/opt/pw-browsers/chromium",) if Path(p).is_file()] + sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))), None)


def to_pdf(html: Path, pdf: Path) -> dict:
    """브라우저가 있으면 PDF로 만들고 실제 쪽수를 센다. 없으면 한 장인지 UNVERIFIED다."""
    exe = chromium()
    if not exe:
        return {"status": "UNVERIFIED", "message": "브라우저가 없어 PDF를 만들지 못함. HTML을 열어 A4로 인쇄하세요"}
    subprocess.run([exe, "--headless", "--no-sandbox", "--disable-gpu", "--disable-background-networking", "--disable-component-update", "--no-pdf-header-footer", f"--print-to-pdf={pdf.resolve()}", html.resolve().as_uri()], capture_output=True, timeout=90)
    if not pdf.exists():
        return {"status": "UNVERIFIED", "message": "PDF 변환 실패"}
    n = len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf.read_bytes()))
    return {"status": "PASS" if n == 1 else "FAIL", "pages": n, "message": f"PDF {n}쪽", "file": str(pdf)}


def write_visit(r: Repo, out: Path, pdf=True, **kw) -> dict:
    """한 장을 넘으면 항목 수를 줄여 다시 만든다. 줄인 건수는 문서 아래에 적힌다. 글자는 자르지 않는다."""
    base = out / f"visit-{today()}"
    for shrink in (1.0, .75, .5, .3):
        v = visit(r, shrink=shrink, **kw)
        write_text(base.with_suffix(".md"), visit_md(v))
        write_text(base.with_suffix(".html"), visit_html(v))
        res = to_pdf(base.with_suffix(".html"), base.with_suffix(".pdf")) if pdf else {"status": "UNVERIFIED", "message": "PDF를 만들지 않음"}
        if res["status"] != "FAIL":
            break
    else:
        res["message"] += ". 항목을 줄여도 한 장을 넘음. 질문이나 약 설명을 짧게 하세요"
    return {"markdown": str(base.with_suffix(".md")), "html": str(base.with_suffix(".html")), "one_page": res, "original_check": v["original_status"], "unverified_values": v["unverified"], "omitted": v["omitted"]}


def summary(r: Repo, start=None, end=None, word=None) -> str:
    """전체, 기간별, 증상별 요약. 원장에 있는 사실만 옮긴다."""
    def keep(e):
        d = event_date(e)
        if start or end:
            if not d:
                return False
            a, b = parse_partial(d)
            if (start and b < parse_partial(start)[0]) or (end and a > parse_partial(end)[1]):
                return False
        return not word or retrieve.matches(word, retrieve.event_text(e))
    evs = [e for e in r.events() if keep(e)]
    title = " ".join(x for x in (word, f"{start or ''}~{end or ''}" if start or end else "", "기록 요약") if x)
    o = [f"# {title}", "", f"유효 기록 {len(evs)}건. 정정·철회된 기록은 뺐습니다.", ""]
    from .store import TYPE_KO
    for t, ko in TYPE_KO.items():
        xs = [e for e in evs if e["type"] == t]
        if xs:
            o += [f"## {ko}", ""] + [f"- {when(e)} · {describe(e)} · {ASSERTION_KO[e['assertion']]} ({e['id']})" for e in xs] + [""]
    return "\n".join(o)


def med_effect(r: Repo, name: str, days: int = 90) -> str:
    """약 시작·중단 전후의 증상과 검사를 나란히 놓는다. 인과관계를 말하지 않는다."""
    from datetime import date, timedelta
    ms = [m for m in med_status(r).values() if retrieve.matches(name, " ".join(filter(None, (m["name"], m["last"]["data"].get("ingredient")))))]
    if not ms:
        raise MedwikiError(f"기록에 없는 약: {name}")
    o = [f"# {ms[0]['name']} 복용 전후", "", "시간 순서만 보여 줍니다. 약 때문이라고 판단할 수 없습니다.", ""]
    for e in ms[0]["log"]:
        d = event_date(e)
        if not d or len(d) < 10:
            o.append(f"- {when(e)} {describe(e)}: 날짜가 정확하지 않아 전후를 나누지 않음")
            continue
        mid = date.fromisoformat(d[:10])
        o += [f"## {d[:10]} {describe(e)}", ""]
        for label, a, b in ((f"이전 {days}일", mid - timedelta(days=days), mid - timedelta(days=1)), (f"이후 {days}일", mid, mid + timedelta(days=days))):
            xs = [x for x in r.events("symptom", "symptom_episode", "test_result") if (event_date(x) or "") and len(event_date(x)) >= 10 and a.isoformat() <= event_date(x)[:10] <= b.isoformat()]
            o += [f"**{label}**", ""] + ([f"- {when(x)} {describe(x)} ({x['id']})" for x in xs] or ["- 기록 없음"]) + [""]
    return "\n".join(o)
