#!/usr/bin/env python3
"""병원 공식 페이지를 직접 열어 의료진의 이름·과·직책·공식 진료 분야를 registry/doctors.json에 등록하고 다시 확인한다.

python3 scripts/collect_registry.py [--only 병원id] [--dry-run]

- robots.txt가 막은 주소는 열지 않는다. 같은 병원에 연달아 요청할 때 쉬어 간다.
- 공개된 직업 정보만 담는다. 사진, 면허번호, 학력, 연락처는 저장하지 않는다.
- 페이지에 없는 값은 만들지 않는다. 다시 열었을 때 사라진 사람은 지우지 않고 '확인 필요'로 돌린다.
- 수집에 실패한 병원의 기존 항목은 그대로 둔다. 180일이 지나면 추천에서 저절로 빠진다.
"""
from __future__ import annotations
import argparse
import html
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from medwiki.util import today  # noqa: E402

UA = "medical-wiki-registry-check/1.0"
OLD_SIGNATURE = {"www.cmcseoul.or.kr", "www.cmcbucheon.or.kr"}
_robots: dict = {}
_last: dict = {}


class Refused(Exception):
    pass


def fetch(url: str, data: dict | None = None) -> str:
    p = urllib.parse.urlsplit(url)
    ctx = None
    if p.netloc in OLD_SIGNATURE:
        ctx = ssl.create_default_context()  # 인증서 검증은 그대로 하고 서명 방식의 최소 강도만 낮춘다
        ctx.set_ciphers("DEFAULT@SECLEVEL=0")
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            with urllib.request.urlopen(urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA}), timeout=30, context=ctx) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code >= 500:
                raise Refused(f"robots.txt를 읽지 못함({e.code})")
            rp.parse([])
        _robots[base] = rp
    if not _robots[base].can_fetch(UA, url):
        raise Refused(f"robots.txt가 막은 주소: {p.path}")
    wait = 0.7 - (time.monotonic() - _last.get(base, 0))
    if wait > 0:
        time.sleep(wait)
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers={"User-Agent": UA}), timeout=60, context=ctx) as r:
            return r.read().decode("utf-8", "replace")
    finally:
        _last[base] = time.monotonic()


def clean(s) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def split_focus(s: str) -> list[str]:
    """괄호 밖의 쉼표에서만 나눈다. 문구는 바꾸지 않는다."""
    out, cur, depth = [], "", 0
    for ch in clean(s):
        depth += (ch in "([") - (ch in ")]")
        if depth <= 0 and ch in ",，‚;":
            out.append(cur)
            cur, depth = "", 0
        else:
            cur += ch
    return [x for x in dict.fromkeys(re.sub(r"^\d+\.\s*", "", x).strip(" .·*-") for x in out + [cur]) if x]


NOTICE = re.compile(r"니다|세요|바랍|예약\s*불가|예약만|전화\s*예약|온라인\s*예약|인터넷\s*예약|초진")


def row(name, dept, position, focus, url, evidence=()):
    """진료 분야 칸에 섞인 예약 안내는 제한 사항으로 옮긴다."""
    parts = split_focus(focus)
    notice = [x for x in parts if NOTICE.search(x)]
    return {"name": re.sub(r"(?<=[가-힣])[A-Z]$", "", clean(name)), "department": clean(dept), "position": clean(position) or None, "official_focus": [x for x in parts if x not in notice], "restrictions": " / ".join(notice) or None,
            "official_url": url, "evidence_urls": list(dict.fromkeys([*evidence, url]))}


def ld_physicians(s: str) -> list[dict]:
    """페이지에 든 schema.org Physician 자료."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("@type") == "Physician":
                out.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for m in re.finditer(r'(?s)<script[^>]*application/ld\+json[^>]*>(.*?)</script>', s):
        try:
            walk(json.loads(m[1]))
        except ValueError:
            continue
    return out


def amc(code, dept):
    url = f"https://www.amc.seoul.kr/asan/staff/base/staffBaseInfoList.do?searchHpCd={code}"
    s = fetch(url)
    for b in re.split(r'<p class="doctor_name">', s)[1:]:
        name = re.search(r"(?s)<a[^>]*>(.*?)</a>", b)
        cells = re.findall(r"(?s)<th scope=\"row\">(.*?)</th>\s*<td>(.*?)</td>", b)
        info = {clean(k): v for k, v in cells}
        depts = [d.strip() for d in clean(info.get("진료과", "")).split(",")]
        if name and dept in depts:
            yield row(name[1], dept, "", info.get("전문분야", ""), url)


def smc(code, dept):
    url = f"https://www.samsunghospital.com/m/smc/reservation/findDoctor.do?dp_code={code}"
    page = 1
    while True:
        s = fetch(url if page == 1 else url + f"&cPage={page}")
        for b in re.split(r'<li class="box-default box-doctor"', s)[1:]:
            d, f = re.search(r"(?s)<h4>\s*<span[^>]*>(.*?)</span>\s*<em>\s*<b>(.*?)</b>(.*?)</em>", b), re.search(r'(?s)<p class="ellipsis[^>]*>(.*?)</p>', b)
            if d and f:
                yield row(d[2], d[1], d[3], f[1], url)
        total = re.search(r'name="totalPageCount" value="(\d+)"', s)
        if not total or page >= int(total[1]):
            return
        page += 1


def cmc(host):
    def run(code, dept):
        url = f"https://{host}/page/department/A/{code}/2"
        for d in json.loads(fetch(f"https://{host}/api/doctor?deptClsf=A&deptCd={code}")):
            t = d.get("doctorTreatment") or {}
            dd = d.get("doctorDept") or {}
            yield row(d.get("drName"), dd.get("deptNm") or dept, d.get("nuHptlJobTitle"), t.get("special") or dd.get("nuSpecial"), url,
                      [f"https://{host}/api/doctor?deptClsf=A&deptCd={code}"])
    return run


def snubh(code, dept):
    url = f"https://www.snubh.org/medical/drMedicalTeam.do?DP_TP=O&DP_CD={code}"
    for d in ld_physicians(fetch(url)):
        yield row(d.get("name"), dept, d.get("jobTitle"), d.get("medicalSpecialty"), html.unescape(d.get("url") or url), [url])


def anam(code, dept):
    page = "https://anam.kumc.or.kr/kr/doctor-department/doctor.do"
    api = f"https://anam.kumc.or.kr/api/doctorApi.do?startIndex=1&pageRow=100&drName=&langType=kr&instNo=1&deptClsf=A&deptCd={code}&chosung="
    for d in json.loads(fetch(api))["doctorList"]:
        dd = d.get("doctorDept") or {}
        yield row(d.get("drName"), dd.get("deptNm") or dept, d.get("hptlJobTitle"), dd.get("special") or (d.get("doctorTreatment") or {}).get("special"), page, [api])


def eumc(code, dept):
    cd, grp = code.split("-")
    url = f"https://seoul.eumc.ac.kr/medical/dept/deptDoctor.do?dept_cd={cd}&grp_yn={grp}"
    for b in re.split(r'<div class="card card-row card-med', fetch(url))[1:]:
        n = re.search(r'(?s)<strong class="title">\s*<a[^>]*>(.*?)<span>(.*?)</span>', b)
        f = re.search(r'(?s)<strong>\s*전문 진료 분야\s*</strong>(.*?)</li>', b)
        if n:
            yield row(n[1], dept, n[2], f[1] if f else "", url)


def cau(code, dept):
    url = f"https://ch.cauhs.or.kr/home/medical/deptProf{code}.do"
    for d in ld_physicians(fetch(url)):
        k = d.get("knowsAbout") or []
        yield row(d.get("name"), (d.get("medicalSpecialty") or {}).get("name") or dept, d.get("jobTitle"), ",".join(k) if isinstance(k, list) else k, url)


def schmc(code, dept):
    api = "https://www.schmc.ac.kr/bucheon/doctr/list/selectIemList.json"
    for d in json.loads(fetch(api, {"lang": "kor", "hsptlCode": "bucheon", "deptNo": code, "searchText": ""}))["data"]:
        pos = [p.strip() for p in (d.get("ofcpsHsptl") or "").split(",") if "전문의" not in p]
        yield row(d.get("doctrNm"), d.get("deptNm") or dept, ", ".join(pos), d.get("spcltyRealm"), f"https://www.schmc.ac.kr/bucheon/doctr/home.do?key=2947&doctrNo={d['doctrNo']}")


def sejong(host):
    def run(code, dept):
        url = f"https://{host}/medical_part/part_01?" + urllib.parse.urlencode({"tab": "team", "depthngnm": dept, "orddeptcd": code})
        s = re.sub(r"(?s)<!--.*?-->", "", fetch(url))
        for b in re.split(r'<div class="doctor_info[^"]*">', s)[1:]:
            n, f = re.search(r"(?s)<h3[^>]*>(.*?)</h3>", b), re.search(r"(?s)진료분야</p>\s*<p[^>]*>(.*?)</p>", b)
            link = re.search(r'href="(/medical_part/part_01_detail\?[^"]+)"', b)
            if n:
                yield row(n[1], dept, "", f[1] if f else "", f"https://{host}" + html.unescape(link[1]) if link else url, [url])
    return run


def inha(code, dept):
    url = f"https://www.inha.com/page/department/medicine/dept/{code}"
    for i in dict.fromkeys(re.findall(r'href="/page/department/medicine/doctor/(\d+)"', fetch(url))):
        one = f"https://www.inha.com/page/department/medicine/doctor/{i}"
        s = fetch(one)
        t = [clean(x) for x in re.split(r"<(?:/?(?:p|div|li|dt|dd|h\d|strong|span|br|td|th|title)\b)[^>]*>", re.sub(r"(?s)<(script|style).*?</\1>|<!--.*?-->", "", s))]
        t = [x for x in t if x]
        name = re.search(r'<p class="name">(.*?)</p>', s)
        if not name:
            continue
        focus = next((t[k + 1] for k, x in enumerate(t[:-1]) if x == "전문분야"), "")
        yield row(name[1], dept, "", focus, one, [url])


def gil(code, dept):
    url = f"https://www.gilhospital.com/web/www/-{code}"
    s = html.unescape(fetch(url))
    more = re.search(r'href="(?:https://www\.gilhospital\.com)?(/web/www/-\d+|/-\d+)"[^>]*>\s*(?:<[^>]+>\s*)*의료진\s*<', s)
    if '<ul class="doctor-list">' not in s and more:
        url = "https://www.gilhospital.com" + more[1]
        s = html.unescape(fetch(url))
    for b in re.split(r'<div class="infomation">', s)[1:]:
        n, f = re.search(r'(?s)<span class="name">(.*?)</span>', b), re.search(r"(?s)진료분야\s*:\s*(.*?)</p>", b)
        i = re.search(r"doctor-like-(\d+)", b)
        if n:
            yield row(n[1], dept, "", f[1] if f else "", url)


def severance_page(url):
    s = re.sub(r"(?s)<!--.*?-->", "", fetch(url))
    m = re.search(r'(?s)<h2[^>]*>(.*?)</h2>\s*<h3 class="title">진료분야</h3>\s*<p class="medical-subject">(.*?)</p>', s)
    if not m:
        return
    t = [clean(x) for x in re.split(r"<[^>]+>", m[1])]
    t = [x for x in t if x]
    if len(t) >= 2:
        yield row(t[0], t[1], "", m[2], url)


# 목록이 막혀 개별 프로필 주소만 여는 병원. 주소는 registry/profile_pages.json에 둔다.
PROFILE_READERS = {"severance": severance_page, "gangnam-severance": severance_page}

# 병원 id → (읽는 함수, {과 코드: 과 이름}). 코드는 각 병원 공식 페이지의 진료과 목록에서 읽은 값이다.
SOURCES = {
    "asan": (amc, {"D008": "심장내과", "D030": "신경과", "D029": "혈관외과", "D036": "재활의학과", "D038": "정형외과", "D005": "내분비내과", "D007": "신장내과", "D001": "가정의학과"}),
    "samsung": (smc, {"IM2": "순환기내과", "NR": "신경과", "OS": "정형외과", "IM4": "내분비대사내과", "IM5": "신장내과", "FM": "가정의학과", "ENT": "이비인후과"}),
    "seoul-st-mary": (cmc("www.cmcseoul.or.kr"), {"89": "순환기내과", "96": "신경과", "187": "혈관ㆍ이식외과", "145": "재활의학과", "157": "정형외과", "23": "내분비내과", "105": "신장내과", "1": "가정의학과", "139": "이비인후과"}),
    "bucheon-st-mary": (cmc("www.cmcbucheon.or.kr"), {"88": "순환기내과", "95": "신경과", "815": "혈관이식외과", "144": "재활의학과", "156": "정형외과", "22": "당뇨병센터 내분비내과", "104": "신장내과", "1623": "가정의학과", "138": "이비인후과"}),
    "snubh": (snubh, {"IMC": "순환기내과", "NR": "신경과", "RH": "재활의학과", "OS": "정형외과", "IME": "내분비대사내과", "IMN": "신장내과", "FM": "가정의학과", "OL": "이비인후과"}),
    "korea-anam": (anam, {"AACC": "순환기내과", "AANU": "신경과", "AATVS": "이식혈관외과", "AARM": "재활의학과", "AAOS": "정형외과", "AAEC": "내분비내과", "AANE": "신장내과", "AAFM": "가정의학과", "AAOL": "이비인후과"}),
    "ewha-seoul": (eumc, {"VIMC-N": "순환기내과", "06-Y": "신경과", "JRH-N": "재활의학과", "JOS-N": "정형외과", "07-Y": "내분비내과", "IMN-N": "신장내과", "FM-N": "가정의학과", "EN-N": "이비인후과"}),
    "chungang": (cau, {"220": "순환기내과", "221": "신경과", "201": "재활의학과", "203": "정형외과", "193": "내분비내과", "223": "신장내과", "190": "가정의학과", "198": "이비인후과"}),
    "schmc-bucheon": (schmc, {"136": "심장내과", "130": "신경과", "314": "혈관외과", "126": "재활의학과", "127": "정형외과", "134": "내분비대사내과", "133": "신장내과", "42": "가정의학과", "119": "이비인후과"}),
    "bucheon-sejong": (sejong("bucheon.sejongh.co.kr"), {"2010400000": "심장내과", "2020000000": "신경과", "2220000000": "재활의학과", "2050000000": "정형외과", "2010500000": "내분비내과", "2010700000": "신장내과", "2230000000": "가정의학과"}),
    "incheon-sejong": (sejong("incheon.sejongh.co.kr"), {"2010400000": "심장내과", "2020000000": "신경과", "2490000000": "혈관외과", "2220000000": "재활의학과", "2050000000": "정형외과", "2460000000": "신경외과(척추)", "2010500000": "내분비내과", "2010700000": "신장내과", "2230000000": "가정의학과"}),
    "inha": (inha, {"CV": "심장내과", "NRNN": "신경과", "vs": "혈관외과", "RM": "재활의학과", "OS": "정형외과", "EDDO": "내분비내과", "NH": "신장내과", "FM": "가정의학과"}),
    "gil": (gil, {"48": "심장내과", "45": "신경과", "61": "혈관외과", "53": "재활의학과", "55": "정형외과", "36": "내분비대사내과", "47": "신장내과", "34": "가정의학과", "52": "이비인후과"}),
}


def merge(old: list[dict], hospital: str, rows: list[dict], depts_done: set[str]) -> list[dict]:
    """같은 사람은 id를 지키며 갱신한다. 목록에서 사라진 사람은 지우지 않고 '확인 필요'로 바꾼다."""
    day, by = today(), {(d["name"], d["department"]): d for d in old if d["hospital_id"] == hospital}
    seq = max((int(d["id"].rsplit("-", 1)[1]) for d in old if d["hospital_id"] == hospital and d["id"].rsplit("-", 1)[1].isdigit()), default=0)
    seen: set = set()
    for r in rows:
        k = (r["name"], r["department"])
        if k in seen or not re.fullmatch(r"[가-힣A-Za-z .·]{2,30}", r["name"]):
            continue
        seen.add(k)
        d = by.get(k)
        if d is None:
            seq += 1
            d = by[k] = {"id": f"{hospital}-{seq:03d}", "name": r["name"], "hospital_id": hospital, "department": r["department"], "papers": [],
                         "affiliation": {"status": "current"}, "first_visit": {"status": "unknown"}}
            old.append(d)
        d.update(position=r["position"], restrictions=r["restrictions"], official_focus=r["official_focus"], official_url=r["official_url"], affiliation={"status": "current"},
                 uncertain=["초진 조건과 대기 기간", "어떤 검사를 직접 하는지"] + ([] if r["official_focus"] else ["공식 목록에 진료 분야가 적혀 있지 않음"]),
                 verification={"status": "verified", "method": "official_page_opened", "checked_on": day, "evidence_urls": r["evidence_urls"]})
    for k, d in by.items():
        if k not in seen and d["department"] in depts_done and d["affiliation"]["status"] == "current":
            d["affiliation"] = {"status": "unknown", "note": f"{day} 공식 목록에서 찾지 못함. 퇴직·이동·과 변경 여부 확인 필요"}
            d["verification"] = {**d["verification"], "status": "needs_check", "method": "missing_from_official_list"}
    return old


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", action="append")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    path = ROOT / "registry" / "doctors.json"
    reg = json.loads(path.read_text(encoding="utf-8"))
    bad = 0
    for hid, (fn, depts) in SOURCES.items():
        if a.only and hid not in a.only:
            continue
        rows, done = [], set()
        for code, dept in depts.items():
            try:
                got = list(fn(code, dept))
            except Exception as e:  # 한 과가 실패해도 다른 과는 계속한다
                got, err = [], f"{type(e).__name__}: {e}"
            else:
                err = "" if got else "읽은 사람 없음(페이지 구조가 바뀌었을 수 있음)"
            if err:
                bad += 1
                print(f"실패  {hid} {dept}: {err}", file=sys.stderr)
                continue
            rows += got
            done |= {dept} | {r["department"] for r in got}
            print(f"{hid} {dept}: {len(got)}명, 진료 분야 있음 {sum(bool(r['official_focus']) for r in got)}명  예) {got[0]['name']} {got[0]['department']} {got[0]['position']} {got[0]['official_focus'][:3]}")
        merge(reg["doctors"], hid, rows, done)
    pages = json.loads((ROOT / "registry" / "profile_pages.json").read_text(encoding="utf-8"))["pages"]
    for hid, urls in pages.items():
        if a.only and hid not in a.only:
            continue
        rows = []
        for u in urls:
            for attempt in range(3):
                try:
                    got = list(PROFILE_READERS[hid](u))
                    err = "" if got else "프로필 구조를 읽지 못함"
                    break
                except Refused as e:
                    got, err = [], str(e)
                    break
                except Exception as e:
                    got, err = [], f"{type(e).__name__}: {e}"
                    time.sleep(3)
            rows += got
            if err:
                bad += 1
                print(f"실패  {hid} {u}: {err}", file=sys.stderr)
        print(f"{hid}: 프로필 {len(rows)}/{len(urls)}쪽")
        merge(reg["doctors"], hid, rows, set())
    reg["doctors"].sort(key=lambda d: d["id"])
    if not a.dry_run:
        path.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"의료진 {len(reg['doctors'])}명, 실패 {bad}건")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
