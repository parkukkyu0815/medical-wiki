"""JSON Schema 2020-12의 부분집합 검증기(표준 라이브러리만 사용).

이 저장소의 스키마가 쓰는 키워드만 지원하고, 모르는 키워드를 만나면 조용히 통과시키지 않고 오류를 낸다.
CI에서는 jsonschema 패키지와 판정이 같은지 무작위 입력으로 대조한다(tests/test_schema.py).
"""
from __future__ import annotations
import json
import re

_IGNORED = {"$schema", "$id", "$defs", "title", "description"}
_TYPES = {
    "object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list), "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool), "boolean": lambda v: isinstance(v, bool), "null": lambda v: v is None,
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
}


def _eq(a, b) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def errors(value, schema: dict, root: dict | None = None, path: str = "") -> list[str]:
    root = root or schema
    out: list[str] = []
    here = path or "(최상위)"
    for kw, arg in schema.items():
        if kw in _IGNORED or kw in ("then", "else"):
            continue
        if kw == "$ref":
            node = root
            for part in arg.removeprefix("#/").split("/"):
                node = node[part]
            out += errors(value, node, root, path)
        elif kw == "type":
            if not _TYPES[arg](value):
                out.append(f"{here}: {arg} 형식이어야 함")
        elif kw == "enum":
            if not any(_eq(value, x) for x in arg):
                out.append(f"{here}: 허용되지 않은 값 {value!r} (허용: {', '.join(map(str, arg))})")
        elif kw == "const":
            if not _eq(value, arg):
                out.append(f"{here}: {arg!r} 이어야 함")
        elif kw == "pattern":
            if isinstance(value, str) and not re.search(arg.replace("$", r"\Z") if arg.endswith("$") else arg, value):
                out.append(f"{here}: 형식이 맞지 않음 {value!r}")
        elif kw == "minLength":
            if isinstance(value, str) and len(value) < arg:
                out.append(f"{here}: 비어 있음")
        elif kw == "maxLength":
            if isinstance(value, str) and len(value) > arg:
                out.append(f"{here}: {arg}자를 넘음")
        elif kw == "minimum":
            if _TYPES["number"](value) and value < arg:
                out.append(f"{here}: {arg} 이상이어야 함")
        elif kw == "maximum":
            if _TYPES["number"](value) and value > arg:
                out.append(f"{here}: {arg} 이하여야 함")
        elif kw == "minItems":
            if isinstance(value, list) and len(value) < arg:
                out.append(f"{here}: 항목이 {arg}개 이상이어야 함")
        elif kw == "items":
            if isinstance(value, list):
                for i, v in enumerate(value):
                    out += errors(v, arg, root, f"{path}[{i}]")
        elif kw == "required":
            if isinstance(value, dict):
                out += [f"{here}: 필수 항목 '{k}' 없음" for k in arg if k not in value]
        elif kw == "properties":
            if isinstance(value, dict):
                for k, sub in arg.items():
                    if k in value:
                        out += errors(value[k], sub, root, f"{path}.{k}" if path else k)
        elif kw == "additionalProperties":
            if arg is not False:
                raise NotImplementedError("additionalProperties는 false만 지원")
            if isinstance(value, dict):
                out += [f"{here}: 정의되지 않은 항목 '{k}'" for k in value if k not in schema.get("properties", {})]
        elif kw == "allOf":
            for sub in arg:
                out += errors(value, sub, root, path)
        elif kw == "if":
            branch = "then" if not errors(value, arg, root, path) else "else"
            if branch in schema:
                out += errors(value, schema[branch], root, path)
        else:
            raise NotImplementedError(f"지원하지 않는 스키마 키워드: {kw}")
    return out


def subschema(schema: dict, name: str) -> dict:
    """$defs의 한 정의를 독립 스키마로 쓴다."""
    return {"$ref": f"#/$defs/{name}", "$defs": schema["$defs"]}
