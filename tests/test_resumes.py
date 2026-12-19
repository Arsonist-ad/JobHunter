"""Offline checks for the resume contract and desktop export."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import model
import resumes
import resume_pdf

context={"contribution":"访谈了 6 人","requirement":"用户研究"}
with patch.object(model,"codex_reply",return_value=(json.dumps({"text":"完成 6 人访谈"}),None)) as fake:
    result=model.generate({"provider":"codex","profile":{"share":True}},rewrite=context)
    assert result["text"]=="完成 6 人访谈" and fake.call_args.args[0]==context
for invalid in ["", "访谈了 60 人", "增长 6%", "团队产出 80 份", None]:
    try:
        model.parse(json.dumps({"text":invalid}),context)
    except ValueError:
        continue
    raise AssertionError(invalid)
with TemporaryDirectory() as tmp:
    folder=Path(tmp).resolve()
    first=resume_pdf.write(folder,"简历",b"one")
    second=resume_pdf.write(folder,"简历",b"two")
    assert first!=second and (folder/first).read_bytes()==b"one"
    assert (folder/second).read_bytes()==b"two"
draft=dict(name="<script>alert(1)</script>",contact="",education="",skills="",target="实习",
           plain=True,compact=True,parts=[])
html=resume_pdf.render(draft)
assert "<script>" not in html and "&lt;script&gt;" in html and "教育背景" not in html
print("Resume contracts PASS")
