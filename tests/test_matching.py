"""Deterministic matching and optional evidence selection, no real service."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import matching
import model

for text, expected in [
    ("每周至少到岗 3 天", ("days",3)), ("每周必须到岗 5 天。", ("days",5)),
    ("连续实习两个月", ("months",2)), ("面向 2027 届毕业生", ("year",2027)),
    ("每周到岗3到5天", None), ("每周到岗3天或远程",None),
    ("每周到岗3天，连续实习两个月",None), ("无需每周到岗5天",None),
    ("熟悉 SQL 优先",None), ("每周至多工作 2 天",None)
]:
    assert matching.threshold(text) == expected, text

job = dict(id=3, required="每周到岗3天\n每周到岗5天", duties="", preferred="")
assert all(r["ambiguous"] for r in matching.requirements(job))
context = {"requirement":"访谈","contributions":["访谈同学","设计原型"]}
for invalid in [[-1], [True], [2], ["0"], None]:
    try:
        model.parse(json.dumps({"indices":invalid}), context)
    except ValueError:
        continue
    raise AssertionError(invalid)
with patch.object(model,"codex_reply",return_value=('{"indices":[0]}',None)) as fake:
    result = model.generate({"provider":"codex","profile":{"share":True}}, evidence=context)
    assert result == {"indices":[0]} and fake.call_args.args[0] == context
print("Matching contracts PASS")
