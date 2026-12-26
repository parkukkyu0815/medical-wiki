"""Apple Health 내보내기(export.zip/xml)를 흘려 읽어 하루 요약 CSV로 만든다. 원본은 저장소에 넣지 않는다."""
from __future__ import annotations
import csv
import io
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from .util import MedwikiError, write_text

KINDS = {
    "HKQuantityTypeIdentifierHeartRate": ("heart_rate", "/min", "avg"), "HKQuantityTypeIdentifierRestingHeartRate": ("resting_heart_rate", "/min", "avg"),
    "HKQuantityTypeIdentifierHeartRateVariabilitySDNN": ("hrv_sdnn", "ms", "avg"), "HKQuantityTypeIdentifierStepCount": ("steps", "count", "sum"),
    "HKQuantityTypeIdentifierOxygenSaturation": ("spo2", "%", "avg"), "HKQuantityTypeIdentifierBloodPressureSystolic": ("sbp", "mm[Hg]", "avg"),
    "HKQuantityTypeIdentifierBloodPressureDiastolic": ("dbp", "mm[Hg]", "avg"), "HKQuantityTypeIdentifierBodyMass": ("body_weight", "kg", "avg"),
}
UNITS = {"heart_rate": {"count/min"}, "resting_heart_rate": {"count/min"}, "hrv_sdnn": {"ms"}, "steps": {"count"}, "spo2": {"%"}, "sbp": {"mmHg"}, "dbp": {"mmHg"}, "body_weight": {"kg"}}


def _open(path: Path):
    if path.suffix.lower() == ".zip":
        z = zipfile.ZipFile(path)
        names = [n for n in z.namelist() if n.endswith(".xml") and "cda" not in n.lower()]
        if not names:
            raise MedwikiError("압축 파일 안에 건강 데이터 XML이 없습니다")
        return z.open(max(names, key=lambda n: z.getinfo(n).file_size))
    return path.open("rb")


def _device_names(sources) -> dict:
    """'홍길동의 Apple Watch'처럼 기기 이름에 실명이 들어가므로 종류와 순번만 남긴다."""
    out, n = {}, defaultdict(int)
    for s in sorted(sources):
        kind = next((k for k in ("Apple Watch", "iPhone", "iPad") if k.lower() in s.lower().replace("\xa0", " ")), "기타 기기")
        n[kind] += 1
        out[s] = kind + (f" {n[kind]}" if n[kind] > 1 else "")
    return out


def summarize(path) -> dict:
    """기기(source)별로 따로 모은다. 걸음 수처럼 겹쳐 세는 값은 기기끼리 더하지 않는다."""
    days, skipped, ecg = defaultdict(list), defaultdict(int), 0
    head = b""
    with _open(Path(path)) as f:
        head = f.read(4096)
    if b"<!ENTITY" in head:  # 내보내기 파일의 DTD에는 ENTITY가 없다
        raise MedwikiError("XML에 ENTITY 선언이 있어 읽지 않습니다")
    with _open(Path(path)) as f:
        depth, root = 0, None
        for ev, el in ET.iterparse(f, events=("start", "end")):
            root = el if root is None else root
            if el.tag == "Correlation":  # 혈압 묶음 안의 기록은 바깥에 한 번 더 나온다. 두 번 세지 않는다
                depth += 1 if ev == "start" else -1
            if ev == "start":
                continue
            if el.tag == "Record" and not depth:
                k = KINDS.get(el.get("type"))
                if k:
                    name, _, _ = k
                    try:
                        v = float(el.get("value"))
                    except (TypeError, ValueError):
                        skipped["숫자가 아님"] += 1
                    else:
                        if el.get("unit") not in UNITS[name]:
                            skipped[f"{name} 단위 {el.get('unit')}"] += 1
                        else:
                            if name == "spo2" and v <= 1:
                                v *= 100
                            days[(el.get("startDate", "")[:10], name, el.get("sourceName", "?"))].append(v)
                root.clear()  # 큰 내보내기 파일에서도 메모리가 늘지 않게 읽은 항목을 버린다
            elif el.tag == "Electrocardiogram":
                ecg += 1
    rows, label = [], _device_names({k[2] for k in days})
    for (day, name, src), vs in sorted(days.items()):
        unit, how = next((u, h) for n, u, h in KINDS.values() if n == name)
        rows.append({"date": day, "metric": name, "unit": unit, "source": label[src], "count": len(vs), "value": round(sum(vs) if how == "sum" else sum(vs) / len(vs), 1), "min": round(min(vs), 1), "max": round(max(vs), 1), "stat": {"sum": "합계", "avg": "평균"}[how]})
    return {"rows": rows, "skipped": dict(skipped), "ecg_records": ecg}


def write_csv(rows, out: Path) -> Path:
    buf = io.StringIO()
    w = csv.DictWriter(buf, ["date", "metric", "unit", "source", "count", "value", "min", "max", "stat"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return write_text(out, buf.getvalue())
