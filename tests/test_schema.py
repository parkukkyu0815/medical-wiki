"""자체 스키마 검증기가 jsonschema 패키지와 같은 판정을 내리는지 무작위 입력으로 대조한다."""
import copy

import jsonschema
import patients
import pytest
from hypothesis import given, settings, strategies as st
from medwiki import minischema
from medwiki.store import SCHEMA, normalize_event

EVENTS = [normalize_event({"patient_id": "synthetic-p01", **e, "source": {**e["source"], "id": "src-abc"}})
          for b in (patients.P01_BASIC, patients.P01_CLINIC, patients.P02_BASIC, patients.P02_TILT, patients.P02_BLOOD, patients.P03) for e in b["events"]]
SCH = minischema.subschema(SCHEMA, "event")
REF = jsonschema.Draft202012Validator(SCH)


@pytest.mark.parametrize("ev", EVENTS, ids=lambda e: e["title"])
def test_valid_events(ev):
    assert minischema.errors(ev, SCH) == [] and REF.is_valid(ev)


JUNK = st.one_of(st.none(), st.booleans(), st.integers(-5, 3000), st.floats(allow_nan=False, allow_infinity=False), st.text("aA0.-가T:Z", max_size=12), st.lists(st.integers(), max_size=2), st.dictionaries(st.sampled_from(["name", "status", "x"]), st.text("a가", max_size=2), max_size=2))


@settings(max_examples=600, deadline=None)
@given(st.sampled_from(EVENTS), st.data())
def test_same_verdict_as_jsonschema(ev, data):
    ev = copy.deepcopy(ev)
    for _ in range(data.draw(st.integers(1, 3))):
        node = ev
        while True:
            keys = list(node) if isinstance(node, dict) else list(range(len(node)))
            if not keys:
                break
            k = data.draw(st.sampled_from(keys))
            if isinstance(node[k], (dict, list)) and node[k] and data.draw(st.booleans()):
                node = node[k]
                continue
            act = data.draw(st.sampled_from(["set", "del", "add", "type"]))
            if act == "set":
                node[k] = data.draw(JUNK)
            elif act == "del":
                del node[k]
            elif act == "add" and isinstance(node, dict):
                node[data.draw(st.sampled_from(["extra", "value", "name", "note"]))] = data.draw(JUNK)
            elif act == "type" and node is ev:
                ev["type"] = data.draw(st.sampled_from(SCHEMA["$defs"]["event"]["properties"]["type"]["enum"]))
            break
    assert (minischema.errors(ev, SCH) == []) == REF.is_valid(ev), ev


def test_unknown_keyword_is_not_silently_accepted():
    with pytest.raises(NotImplementedError):
        minischema.errors("x", {"format": "date"})


def test_schema_itself_is_valid():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
