"""단위 변환과 검사 항목 표. 계수는 분자량으로 따로 계산한 값과 견준다."""
from decimal import Decimal

import pytest
from hypothesis import given, strategies as st

from medwiki import units
from medwiki.util import MedwikiError

# (항목, 단위, 표준 단위, 분자량 g/mol). 표준 계수를 베끼지 않고 원자량에서 계산한다.
C, H, N, O, NA, K, CA = (Decimal(x) for x in ("12.011", "1.008", "14.007", "15.999", "22.990", "39.098", "40.078"))
MW = {
    "glucose_fasting": 6 * C + 12 * H + 6 * O, "glucose_random": 6 * C + 12 * H + 6 * O, "creatinine": 4 * C + 7 * H + 3 * N + O,
    "total_cholesterol": 27 * C + 46 * H + O, "ldl_cholesterol": 27 * C + 46 * H + O, "hdl_cholesterol": 27 * C + 46 * H + O,
    "uric_acid": 5 * C + 4 * H + 4 * N + 3 * O, "total_bilirubin": 33 * C + 36 * H + 4 * N + 6 * O, "calcium": CA,
}


@pytest.mark.parametrize("key", sorted(MW))
def test_molar_factors(key):
    unit = "umol/L" if key in ("creatinine", "total_bilirubin", "uric_acid") and "umol/L" in units.catalog()[key]["units"] else "mmol/L"
    if unit not in units.catalog()[key]["units"]:
        pytest.skip(f"{key}에 {unit} 변환이 등록되지 않음")
    scale = Decimal(1) if unit == "mmol/L" else Decimal("0.001")
    want = MW[key] / 10 * scale  # mmol/L → mg/dL
    got = units.convert(key, "1", unit, "mg/dL")
    assert abs(got / want - 1) < Decimal("0.003"), (key, got, want)


def test_hba1c_ifcc_master_equation():
    # NGSP(%) = 0.09148 × IFCC(mmol/mol) + 2.152
    assert abs(units.convert("hba1c", "48", "mmol/mol", "%") - Decimal("6.543")) < Decimal("0.01")
    assert abs(units.convert("hba1c", "6.5", "%", "mmol/mol") - Decimal("47.5")) < Decimal("0.1")


def test_crp_mg_per_l_is_not_mg_per_dl():
    assert units.convert("crp", "12.0", "mg/L", "mg/dL") == Decimal("1.2")
    assert units.convert("crp", "1.2", "mg/dL") == Decimal("12")


ALL = [(k, a, b) for k, t in units.catalog().items() for a in t["units"] for b in t["units"]]


@given(st.sampled_from(ALL), st.decimals("0.001", "100000", places=3))
def test_round_trip(case, v):
    k, a, b = case
    back = units.convert(k, str(units.convert(k, str(v), a, b).quantize(Decimal("1e-15"))), b, a)
    assert abs(back - v) <= abs(v) * Decimal("1e-9") + Decimal("1e-9")


@given(st.sampled_from(ALL), st.decimals("0.001", "10000", places=3), st.decimals("0.001", "10000", places=3))
def test_order_is_preserved(case, x, y):
    k, a, b = case
    assert (x < y) == (units.convert(k, str(x), a, b) < units.convert(k, str(y), a, b))


@pytest.mark.parametrize("k,u", [("ldl_cholesterol", "g/dL"), ("crp", ""), ("hemoglobin", "mg/L"), ("crp", "mmol/L")])
def test_unregistered_units_are_refused(k, u):
    with pytest.raises(MedwikiError):
        units.convert(k, "1", u)


@pytest.mark.parametrize("bad", ["12,0", "1.2.3", "약 5", "1,23", "", "٣", "1e5"])
def test_ambiguous_numbers_are_refused(bad):
    with pytest.raises(ValueError):
        units.to_decimal(bad)


def test_catalog_is_consistent():
    for k, t in units.catalog().items():
        assert Decimal(t["units"][t["unit"]]["factor"]) == 1 and Decimal(t["units"][t["unit"]].get("offset", "0")) == 0, k
        lo, hi = map(Decimal, t["plausible"])
        assert lo < hi, k
    assert len(units.catalog()) == 48


def test_find_test_does_not_guess():
    assert units.find_test("SGPT") == units.find_test("ALT") == "alt"
    assert units.find_test("혈당") != units.find_test("공복혈당") or units.find_test("혈당") is None
    assert units.find_test("알 수 없는 검사") is None
    assert units.find_test("hs-CRP") == "hs_crp" and units.find_test("CRP") == "crp"
