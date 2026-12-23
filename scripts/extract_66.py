#!/usr/bin/env python3
"""6.6 원본 HTML에서 const DATA(150개)를 무손실 추출한다.
- js/data-library66.json : 원본 그대로의 JSON (검증 기준)
- js/data-library66.js   : ES Module (로컬 파일에서도 동작하도록 인라인)
"""
import json, re, sys, hashlib, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = pathlib.Path("/workspace/attachments/2026-12-23/NOAH_Prompt_Library_6.6-287d4f90ad9c4ca18bb720d78a4d53c0.html")
if len(sys.argv) > 1:
    SRC = pathlib.Path(sys.argv[1])

html = SRC.read_text(encoding="utf-8")
m = re.search(r"const DATA=(\[.*?\]);\s*\n", html, re.S)
if not m:
    raise SystemExit("DATA 배열을 찾을 수 없습니다")
data = json.loads(m.group(1))
assert len(data) == 150, f"expected 150, got {len(data)}"
assert [d["id"] for d in data] == list(range(1, 151))
fields = ["id", "cat", "topic", "level", "fields", "rule", "format", "questions", "task", "check"]
for d in data:
    assert set(d.keys()) == set(fields), d.get("id")
    for q in d["questions"]:
        assert set(q.keys()) == {"label", "key"}

json_text = json.dumps(data, ensure_ascii=False)
(ROOT / "js" / "data-library66.json").write_text(json_text, encoding="utf-8")
js = "// AUTO-GENERATED from NOAH_Prompt_Library_6.6 HTML — do not edit by hand.\n"
js += "// 6.6 원본 const DATA 150개를 한 글자도 바꾸지 않고 그대로 담았습니다.\n"
js += "export const LIBRARY66 = " + json_text + ";\n"
js += "export const LIBRARY66_SOURCE_SHA256 = " + json.dumps(hashlib.sha256(m.group(1).encode("utf-8")).hexdigest()) + ";\n"
(ROOT / "js" / "data-library66.js").write_text(js, encoding="utf-8")
print("ok", len(data), hashlib.sha256(m.group(1).encode("utf-8")).hexdigest())
