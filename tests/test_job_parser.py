"""Contract and privacy checks. Neither transport calls a live model."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model
import job_parser as parser

samples = [
    ("负责用户访谈与原型设计。每周至少到岗 3 天，熟悉 SQL 优先。",
     [("duties","负责用户访谈与原型设计"),("required","每周至少到岗 3 天"),("preferred","熟悉 SQL 优先")]),
    ("每周必须到岗 5 天，连续实习两个月。", [("required","每周必须到岗 5 天"),("required","连续实习两个月")]),
    ("面向 2027 届毕业生，有活动运营经历者优先。",
     [("required","面向 2027 届毕业生"),("preferred","有活动运营经历者优先")])
]

for text, expected in samples:
    items = [dict(field=k,quote=q) for k,q in expected]
    assert parser.validate_items(items + items, text) == items

# Fictional mixed-language requirements. Preserve alternatives and duration as written.
group = "至少掌握以下一项：\n* 绘画\n* 摄影"
days = "Available onsite 2 days per week for 3 months."
items_to_keep = [dict(field="required", quote=s) for s in (group, days)]
assert parser.validate_items(items_to_keep, group+"\n"+days) == items_to_keep
for invalid in [None, [1], [{}], [dict(field="title",quote="技能")],
                [dict(field="required",quote="熟悉 SQL 优先")],
                [dict(field="required",quote="熟悉 SQL")],
                [dict(field="required",quote="必须会英语")],
                [dict(field=k,quote="用户访谈") for k in ("required","duties")]]:
    try:
        parser.validate_items(invalid, samples[0][0])
    except ValueError:
        continue
    raise AssertionError(invalid)

cfg = dict(provider="api",base="https://mock.invalid/v1",model="fixture",key="test-only",
           profile={"name":"虚构"}, turns=["其他数据"])
ctx = {"description":text}
raw = json.dumps({"items":items})
with patch.object(model.http.client,"HTTPSConnection") as transport:
    conn = transport.return_value
    response = conn.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps({"choices":[{"message":{"content":raw}}],
                                            "usage":{"prompt_tokens":3,"completion_tokens":2}}).encode()
    result = model.generate(cfg, job_text=text)
    assert result == {"items":items, "tokens":5}
    assert json.loads(json.loads(conn.request.call_args.args[2])["messages"][1]["content"]) == ctx
    response.read.return_value = b'{}'
    try:
        model.generate(cfg, job_text=text)
    except (KeyError, ValueError):
        pass
    else:
        raise AssertionError("missing model output")
with patch.object(model,"codex_reply",return_value=(raw,None)) as codex:
    assert model.generate(dict(cfg,provider="codex"),job_text=text)["items"] == items
    assert codex.call_args.args[0] == ctx
print("Job parser contracts PASS")
