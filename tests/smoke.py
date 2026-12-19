import sys, threading, sqlite3, socket, ssl
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import start
import storage
import json
from unittest.mock import patch
import model as adapter
from http.server import BaseHTTPRequestHandler

assert "身份验证" in adapter.codex_issue("unexpected status 401")
assert "受限" in adapter.codex_issue("HTTP 429")
assert "默认模型" in adapter.codex_issue("model_not_found")
assert not adapter.codex_issue("read 403 bytes")

with patch.object(adapter.http.client,"HTTPSConnection") as transport, patch.object(adapter.time,"sleep"):
    conn=transport.return_value
    conf=dict(base="https://mock.invalid/v1",key="test-only",model="fixture",effort="medium")
    conn.connect.side_effect=[OSError(),OSError(),None]
    conn.getresponse.return_value.status=401
    stages=[]
    assert "401" in adapter.generate(conf,stages.append)["error"]
    assert "正在重连 1/2" in stages and "正在重连 2/2" in stages
    assert conn.request.call_count==1
    assert json.loads(conn.request.call_args.args[2])["reasoning_effort"]=="medium"
    conn.connect.side_effect=None
    conn.getresponse.side_effect=ConnectionResetError()
    try:
        adapter.generate({**conf,"effort":""})
    except ConnectionResetError:
        pass
    else:
        raise AssertionError("missing disconnect")
    assert conn.request.call_count==2
    assert "reasoning_effort" not in json.loads(conn.request.call_args.args[2])

with patch.object(adapter.http.client,"HTTPSConnection") as transport:
    conn=transport.return_value
    network=dict(mode="network",base=conf["base"])
    trial=dict(mode="trial",base=conf["base"],model="fixture",confirmed=True,revision="v1")
    def saved():
        return dict(conf,provider="api",revision="v1")
    for exc,code in [(socket.gaierror(),"dns"),(ssl.SSLCertVerificationError(),"certificate"),
                     (ssl.SSLError(),"tls"),(ConnectionRefusedError(),"refused"),(TimeoutError(),"connect_timeout")]:
        conn.connect.side_effect=exc
        assert adapter.check_model(network,None)["code"]==code
    conn.connect.side_effect=None
    assert adapter.check_model(network,None)["ok"]
    for change in [dict(confirmed=False),dict(revision="old"),dict(base="https://other.invalid"),dict(profile={})]:
        assert not adapter.check_model({**trial,**change},saved)["ok"]
    conn.request.assert_not_called()
    conn.getresponse.side_effect=TimeoutError("test-only")
    result=adapter.check_model(trial,saved)
    assert result["code"]=="response_timeout" and "test-only" not in str(result)
    conn.request.assert_called_once()
    conn.getresponse.side_effect=None
    conn.getresponse.return_value.status=200
    conn.getresponse.return_value.read.return_value=b"invalid"
    assert adapter.check_model(trial,saved)["code"]=="format"

questions=[
    dict(id="work",type="multiple",question="你在公众号负责什么？",options=["排版","采访","选题"],dependsOn="",when=""),
    dict(id="method",type="single",question="你用什么方式采访？",options=["线上","线下"],dependsOn="work",when="采访"),
    dict(id="stage",type="single",question="文章进展如何？",options=["初稿","发布"],dependsOn="",when=""),
    dict(id="more",type="text",question="还有具体反馈吗？",options=[],dependsOn="",when=""),
]
survey_ctx=dict(survey=True,finish=False,turns=[dict(answer="帮社团做了公众号")])
assert adapter.parse(json.dumps(dict(questions=questions)),survey_ctx)["questions"]==questions
legacy=dict(question="你负责什么？",title="项目",mine="",team="",polished="",skills=[])
assert adapter.parse(json.dumps(legacy),{})==legacy
assert "questions" not in adapter.reply_schema({"finish":True})["required"]
for context,module in [
    ({"description":"负责排版"},adapter.job_parser),
    ({"requirement":"排版","contributions":["我负责排版"]},adapter.matching),
    ({"requirement":"排版","contribution":"我负责排版"},adapter.resumes),
]:
    assert adapter.task_prompt(context)==module.PROMPT
    assert adapter.reply_schema(context)["properties"]==module.PROPERTIES
with patch.object(adapter.shutil,"which",return_value="mock-codex"), patch.object(adapter.subprocess,"run",
        return_value=adapter.subprocess.CompletedProcess([],0,b"Logged in using ChatGPT",b"")):
    def fake_questions(args, folder, env, message, emit):
        schema=json.loads(Path(args[args.index("--output-schema")+1]).read_text())
        assert "questions" in schema["required"] and "question" not in schema["required"]
        assert "一次生成" in message and "帮社团做了公众号" in message
        Path(args[args.index("--output-last-message")+1]).write_text(json.dumps({"questions":questions}))
        return {"input_tokens":12,"output_tokens":8}
    with patch.object(adapter,"run_stream",side_effect=fake_questions) as stream:
        response=adapter.generate(dict(survey_ctx,provider="codex"))
        assert response=={"questions":questions,"tokens":20} and stream.call_count==1
for invalid in [None, [], [questions[1]], [*questions,questions[0]], [dict(questions[0],options=["重复","重复"])],
                [dict(questions[0],type="html")], [dict(questions[0],options=["A",123])],
                [questions[0],dict(questions[1],when="其他")], [dict(questions[0],question=" ")],
                [dict(questions[0],id=str(i),question=str(i)) for i in range(7)]]:
    try:
        adapter.parse(json.dumps(dict(questions=invalid)),survey_ctx)
    except (ValueError, KeyError):
        pass
    else:
        raise AssertionError("accepted invalid questionnaire")

class Fixture(BaseHTTPRequestHandler):
    calls=[]
    mode="normal"
    trials = 0
    def do_POST(self):
        assert self.path=="/v1/chat/completions"
        payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert payload["model"]=="fixture"
        if self.headers.get("Authorization")!="Bearer test-only":
            return self.send_error(401)
        if len(payload["messages"])==1:
            assert payload["messages"]==[{"role":"user","content":"请只回复 OK"}]
            Fixture.trials+=1
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"choices":[{"message":{"content":"OK"}}]}')
            return
        ctx=json.loads(payload["messages"][1]["content"])
        assert "key" not in ctx and "profile" not in ctx
        Fixture.calls.append(ctx)
        draft=dict(question="",title="社团公众号",mine="排版",team="",skills=["内容排版"],
                   polished="承担公众号图文排版。" if ctx.get("previous") else "负责公众号排版。")
        if ctx.get("survey"):
            assert not ctx["finish"] and "questions" in payload["messages"][0]["content"]
            assert ctx["turns"][0]["answer"].startswith("帮社团")
            draft=dict(questions=questions) if Fixture.mode!="enough" else dict(draft,questions=[])
        if Fixture.mode=="bad":
            draft={"questions":[questions[1]]}
        if Fixture.mode=="wait":
            waiting.set()
            assert release.wait(10)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"usage":{"prompt_tokens":80,"completion_tokens":20},"choices":[{"message":{"content":json.dumps(draft)}}]}).encode())

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    start.DB = Path(tmp)/"test.db"
    db=sqlite3.connect(start.DB)
    db.execute("CREATE TABLE records(id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")
    db.close()
    start.init_db()
    assert start.read_profile()=={}
    start.DB=Path(tmp)/"fresh"/"records.db"
    start.init_db()
    start.init_db()
    assert start.read_profile() is None
    server=start.LocalServer((start.HOST,0),start.Handler)
    try:
        duplicate=start.LocalServer(server.server_address,start.Handler)
    except OSError:
        pass
    else:
        duplicate.server_close()
        raise AssertionError("duplicate server bound the same port")
    start.PORT=server.server_port
    start.ORIGIN=f"http://127.0.0.1:{start.PORT}"
    threading.Thread(target=server.serve_forever,daemon=True).start()
    args=["--disable-background-timer-throttling","--disable-renderer-backgrounding"]
    if sys.platform.startswith("linux"):
        args.extend(["--disable-gpu","--disable-dev-shm-usage","--no-zygote","--single-process"])
    browser=pw.chromium.launch(args=args)
    page=browser.new_page(viewport={"width":1340,"height":880})
    page.set_default_timeout(15000)
    page.on("pageerror",lambda e: print(e))
    waiting,release=threading.Event(),threading.Event()
    page.goto(start.ORIGIN)
    click=lambda text:page.get_by_text(text,exact=True).first.click()
    click("跳过")
    page.locator("dialog").wait_for(state="detached")
    start.init_db()
    assert start.read_profile()=={}
    page.reload()
    click("基本资料")
    click("取消")
    start.DB=Path(tmp)/"second"/"records.db"
    start.init_db()
    page.reload()
    page.get_by_label("专业").fill("工业设计")
    page.get_by_label("学历").select_option("本科")
    year=page.get_by_label("毕业年份")
    month=page.get_by_label("毕业月份")
    page.locator(".graduation .chips button").first.click()
    assert year.input_value() and month.input_value()=="06"
    click("清空")
    assert not year.input_value() and not month.input_value()
    year.select_option("2028")
    click("保存并开始")
    assert month.evaluate("el=>el.validity.valueMissing")
    month.select_option("06")
    page.get_by_label("意向岗位").fill("设计实习")
    click("保存并开始")
    page.locator("dialog").wait_for(state="detached")
    start.init_db()
    assert start.read_profile()==dict(major="工业设计",degree="本科",graduation="2028-06",goal="设计实习")
    page.reload()
    click("基本资料")
    assert page.get_by_label("专业").input_value()=="工业设计"
    assert year.input_value()=="2028" and month.input_value()=="06"
    click("取消")
    page.get_by_text("示例经历").wait_for()
    box=page.get_by_label("经历描述")
    send=page.get_by_role("button",name="发送",exact=True)
    assert send.is_disabled()
    box.fill("草稿")
    for kind, expected in zip("课程 项目 实习 比赛 活动".split(),["哪门课","什么项目","什么岗位","什么比赛","什么活动"]):
        click(kind)
        assert expected in page.locator(".question").inner_text()
        assert box.input_value()=="草稿" and not page.locator("dialog").count()
    click("活动")
    box.fill("参加比赛，团队收回120份问卷")
    box.press("Shift+Enter")
    assert "\n" in box.input_value()
    box.press("Enter")
    assert "负责哪一部分" in page.locator(".question").inner_text()
    page.get_by_label("回答问题").fill("清洗问卷")
    send.click()
    assert "比赛结果" in page.locator(".question").inner_text()
    click("跳过这个问题")
    click("核对经历")
    assert page.get_by_label("我具体").input_value()=="清洗问卷"
    assert page.get_by_label("团队成果").input_value()=="团队收回120份问卷"
    click("保存经历")
    page.get_by_text("最近记录").wait_for()
    page.reload()
    click("经历库")
    page.get_by_placeholder("搜索经历或关键词").fill("清洗")
    click("参加比赛")
    page.get_by_label("标题").fill("数学竞赛")
    click("保存经历")
    page.get_by_text("数学竞赛").wait_for()
    click("简历素材")
    page.get_by_role("checkbox").check()
    assert page.locator("pre").inner_text()=="数学竞赛\n• 清洗问卷"
    click("数学竞赛")
    page.once("dialog",lambda d:d.accept())
    click("删除")
    page.get_by_text("还没有记录",exact=False).wait_for()
    click("成长首页")
    box.fill("NovaArk，团队上线了试玩版，我负责用 Godot 制作场景")
    send.click()
    click("跳过这个问题")
    click("核对经历")
    click("+ Godot")
    page.get_by_label("技能标签").fill("Godot，godot")
    click("保存经历")
    page.get_by_text("最近记录").wait_for()
    records=lambda:page.request.get(start.ORIGIN+"/records").json()
    original=records()[0]
    assert original["skills"]=="Godot"
    box.fill("novaark 上线了，我用 Python 分析了反馈")
    link=page.get_by_role("button",name="补充到「NovaArk」")
    link.click()
    page.get_by_label("关闭",exact=True).click()
    assert records()==[original]
    link.click()
    click("+ Python")
    click("确认更新")
    page.locator("dialog").wait_for(state="detached")
    updated,=records()
    assert updated["id"]==original["id"] and updated["version"]==2
    assert updated["body"].startswith(original["body"]+"\n") and updated["skills"]=="Godot、Python"
    assert "Python" in updated["mine"] and "Godot" in updated["mine"]
    stale=page.request.post(start.ORIGIN+"/records",headers={"Origin":start.ORIGIN,"X-Library":start.locations.version},data=original)
    assert stale.status==409 and records()==[updated]
    box.fill("上次做的游戏发布了，我负责更新教程")
    send.click()
    click("跳过这个问题")
    page.get_by_label("选择要补充的经历").select_option(str(original["id"]))
    assert "更新教程" in page.get_by_label("我具体").input_value()
    page.get_by_label("关闭",exact=True).click()
    assert records()==[updated]
    page.reload()
    click("经历库")
    click("Python · 1")
    click("NovaArk")
    click("历史版本 · 1 次更新")
    page.locator(".history details summary").click()
    assert original["body"] in page.locator(".history").inner_text()
    page.once("dialog",lambda d:d.accept())
    click("删除")
    page.get_by_text("还没有记录",exact=False).wait_for()
    assert page.request.get(start.ORIGIN+f"/records/{original['id']}/history").json()==[]
    click("成长首页")
    box.fill("参加比赛，团队收回120份问卷，我负责清洗")
    send.click()
    assert "比赛结果" in page.locator(".question").inner_text()
    page.reload()
    model=start.ThreadingHTTPServer((start.HOST,0),Fixture)
    threading.Thread(target=model.serve_forever,daemon=True).start()
    click("配置 AI")
    page.locator(".storage summary").click()
    page.get_by_text(str(start.DB.resolve()),exact=True).wait_for()
    page.get_by_text("AI 配置 · 未保存",exact=True).wait_for()
    page.locator(".storage summary").click()
    vendor=page.get_by_label("服务商",exact=True)
    names=page.get_by_label("模型名称",exact=True)
    assert vendor.input_value()=="https://api.openai.com/v1"
    vendor.select_option("https://api.deepseek.com")
    assert names.input_value()=="deepseek-flash"
    names.select_option("deepseek-v4-pro")
    page.get_by_label("API Key").fill("test-only")
    vendor.select_option("https://open.bigmodel.cn/api/paas/v4")
    assert page.get_by_label("API Key").input_value()==""
    assert names.input_value()=="glm-5.3-flash"
    names.select_option("custom")
    page.get_by_label("自定义模型 ID").fill("example")
    vendor.select_option("")
    page.get_by_label("服务地址").fill(f"http://127.0.0.1:{model.server_port}/v1")
    page.get_by_label("模型名称").fill("fixture")
    click("检查网络")
    page.get_by_text("本机 TCP 连接成功",exact=False).wait_for()
    click("测试模型连接")
    click("取消测试")
    assert Fixture.trials==0
    page.get_by_label("API Key").fill("test-only")
    click("测试模型连接")
    click("确认发送一次")
    page.get_by_text("模型已回复",exact=False).wait_for()
    assert Fixture.trials==1 and not start.read_config()
    page.get_by_label("API Key").fill("")
    assert page.get_by_text("模型已回复",exact=False).count()==0
    click("启用 AI")
    box.fill("帮社团做了公众号")
    send.click()
    page.get_by_text("HTTP 401",exact=False).wait_for()
    assert box.input_value()=="帮社团做了公众号"
    page.get_by_role("button",name="AI 已启用").click()
    page.get_by_label("API Key").fill("test-only")
    click("启用 AI")
    send.click()
    work_question=page.locator(".survey-title").get_by_text("你在公众号负责什么？",exact=True)
    work_question.wait_for()
    assert len(Fixture.calls)==1
    assert Fixture.calls[0]["turns"][0]["answer"]=="帮社团做了公众号"
    page.set_viewport_size({"width":360,"height":800})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    bar=page.locator(".survey-submit").bounding_box()
    assert bar["y"]+bar["height"]<=page.locator("aside").bounding_box()["y"]+1
    click("采访")
    click("线上")
    click("排版")
    click("采访")
    assert page.get_by_text("你用什么方式采访？").count()==0
    click("初稿")
    click("发布")
    assert page.get_by_role("button",name="初稿").get_attribute("aria-pressed")=="false"
    page.locator("#survey-stage").get_by_role("button",name="清空").click()
    page.get_by_role("textbox",name="还有具体反馈吗？",exact=True).fill("待核对")
    page.locator("#survey-more").get_by_role("button",name="清空").click()
    page.locator("#survey-more").get_by_role("button",name="跳过").click()
    assert len(Fixture.calls)==1
    click("预览经历草稿")
    page.get_by_text("负责公众号排版。",exact=True).wait_for()
    assert len(Fixture.calls)==2 and Fixture.calls[-1]["finish"]
    assert [t["answer"] for t in Fixture.calls[-1]["turns"]]==["帮社团做了公众号","排版"]
    assert set(Fixture.calls[-1]["turns"][1])=={"key","question","answer"}
    assert "线上" not in json.dumps(Fixture.calls[-1],ensure_ascii=False)
    click("返回修改回答")
    page.set_viewport_size({"width":1280,"height":850})
    work_question.click()
    assert not page.get_by_role("button",name="排版",exact=True).count()
    work_question.click()
    assert page.get_by_role("button",name="排版",exact=True).get_attribute("aria-pressed")=="true"
    Fixture.mode="bad"
    click("预览经历草稿")
    page.get_by_role("alert").filter(has_text="内容已保留").wait_for()
    assert len(Fixture.calls)==3
    assert page.get_by_role("button",name="排版",exact=True).get_attribute("aria-pressed")=="true"
    Fixture.mode="wait"
    click("预览经历草稿")
    assert waiting.wait(5)
    click("取消")
    release.set()
    assert len(Fixture.calls)==4
    assert page.get_by_role("button",name="排版",exact=True).is_enabled()
    Fixture.mode="normal"
    click("预览经历草稿")
    page.get_by_text("负责公众号排版。",exact=True).wait_for()
    click("核对经历")
    assert page.request.get(start.ORIGIN+"/records").json()==[]
    click("重新生成")
    from playwright.sync_api import expect
    expect(page.get_by_label("简历润色稿")).to_have_value("承担公众号图文排版。")
    page.get_by_label("简历润色稿").fill("负责社团公众号图文排版。")
    click("保存经历")
    page.get_by_text("最近记录").wait_for()
    page.reload()
    page.get_by_text("配置 AI").wait_for()
    saved=page.request.get(start.ORIGIN+"/records").json()[0]
    assert "test-only" not in str(saved) and saved["body"]=="帮社团做了公众号\n排版"
    assert saved["skills"]=="内容排版"
    click("简历素材")
    page.get_by_role("checkbox").check()
    assert page.locator("pre").inner_text()=="社团公众号\n• 负责社团公众号图文排版。"
    click("设置")
    vendor.select_option("")
    page.get_by_label("服务地址").fill(f"http://127.0.0.1:{model.server_port}/v1")
    page.get_by_label("模型名称").fill("fixture")
    page.get_by_label("API Key").fill("test-only")
    page.get_by_label("在这台电脑上记住配置").check()
    click("启用 AI")
    click("成长首页")
    page.get_by_role("button",name="AI 已启用").wait_for()
    cfg=start.DB.with_name("model.json")
    assert cfg.is_file() and cfg.parent==start.DB.parent
    assert json.loads(cfg.read_text(encoding="utf8"))["key"]=="test-only"
    if sys.platform!="win32":
        assert cfg.stat().st_mode & 0o077 == 0
    public=page.request.get(start.ORIGIN+"/config").json()
    assert public["hasKey"] and "test-only" not in str(public)
    page.reload()
    page.get_by_role("button",name="AI 已启用").click()
    assert not page.get_by_label("API Key").input_value()
    page.locator(".storage summary").click()
    page.get_by_text(str(cfg.resolve()),exact=True).wait_for()
    assert "明文密钥" in page.locator(".storage").inner_text()
    assert "test-only" not in page.locator(".storage").inner_text()
    page.locator(".storage summary").click()
    page.get_by_label("服务地址").fill("https://other.invalid/v1")
    assert page.get_by_role("button",name="启用 AI",exact=True).is_disabled()
    page.get_by_label("关闭",exact=True).click()
    before_calls=len(Fixture.calls)
    Fixture.mode="bad"
    box.fill("帮社团做了公众号，我负责排版")
    send.click()
    page.get_by_role("alert").filter(has_text="有效问卷").wait_for()
    assert box.input_value()=="帮社团做了公众号，我负责排版"
    Fixture.mode="enough"
    send.click()
    page.get_by_text("负责公众号排版。",exact=True).wait_for()
    assert len(Fixture.calls)==before_calls+2 and not page.locator(".survey").count()
    assert len(records())==1
    page.once("dialog",lambda d:d.accept())
    click("结束记录")
    Fixture.mode="normal"
    box.fill("帮社团做了公众号")
    send.click()
    work_question.wait_for()
    click("排版")
    click("采访")
    click("线下")
    click("经历库")
    click("成长首页")
    assert page.get_by_role("button",name="线下",exact=True).get_attribute("aria-pressed")=="true"
    page.once("dialog",lambda d:d.accept())
    click("重新填写")
    assert not page.locator("#survey-method").count()
    click("排版")
    page.get_by_role("button",name="AI 已启用").click()
    click("清除 AI 配置")
    page.get_by_text("配置 AI").wait_for()
    assert not cfg.exists()
    before_calls=len(Fixture.calls)
    click("本地整理草稿")
    click("核对新经历")
    assert page.get_by_label("我具体").input_value()=="排版"
    page.keyboard.press("Escape")
    click("返回修改回答")
    assert len(Fixture.calls)==before_calls
    assert page.get_by_role("button",name="排版",exact=True).get_attribute("aria-pressed")=="true"
    assert len(page.request.get(start.ORIGIN+"/records").json())==1
    # Rebuild from current answers only. Progress and team feedback aren't personal work.
    click("排版")
    click("发布")
    page.get_by_label("还有具体反馈吗？").fill("团队收到好评")
    click("本地整理草稿")
    click("核对新经历")
    assert page.get_by_label("我具体").input_value()==""
    assert page.get_by_label("团队成果").input_value()=="团队收到好评"
    page.keyboard.press("Escape")
    click("返回修改回答")
    page.get_by_label("还有具体反馈吗？").fill("我负责校对，团队收到好评")
    click("排版")
    click("选题")
    click("本地整理草稿")
    click("核对新经历")
    assert page.get_by_label("我具体").input_value()=="排版、选题；我负责校对"
    assert page.get_by_label("团队成果").input_value()=="团队收到好评"
    click("保存经历")
    page.locator("dialog").wait_for(state="detached")
    page.reload()
    click("简历素材")
    local=page.get_by_role("checkbox",name="选择帮社团做了公众号",exact=True)
    expect(local).to_be_enabled()
    local.check()
    assert page.locator("pre").inner_text()=="帮社团做了公众号\n• 排版、选题；我负责校对"
    assert len(Fixture.calls)==before_calls

    # 同一分工题中的选项、团队反馈和他人分工，分别核对保存后的简历素材。
    ai_requests=[]
    page.on("request",lambda req: ai_requests.append(req.method) if req.url==start.ORIGIN+"/ai" else None)
    for title,pick,note,mine,team in [
        ("公众号团队反馈","排版","团队收到好评","排版","团队收到好评"),
        ("公众号多人分工","","我负责排版，其他人负责采访","我负责排版",""),
        ("公众号另一位同学","","我负责排版，另一位同学负责采访","我负责排版",""),
        ("公众号我的同学","","我负责排版，我的同学负责采访","我负责排版",""),
        ("公众号英文逗号","","我负责排版,其他人负责采访","我负责排版",""),
        ("公众号顿号分工","","我负责排版、另一位同学负责采访","我负责排版",""),
        ("公众号空格分工","","我负责排版 其余同学负责采访","我负责排版",""),
        ("公众号转折分工","","我负责排版但采访由另一位同学负责","我负责排版",""),
        ("公众号括号分工","","我负责排版（采访由小王负责）","我负责排版",""),
        ("公众号本人并列","","我负责排版、校对和发布","我负责排版、校对和发布",""),
        ("公众号并列后换人","","我负责排版、校对、采访由小王负责","我负责排版、校对",""),
        ("公众号分工带空格","","我负责排版、 小王 承担采访","我负责排版",""),
        ("公众号括号补充","","我负责排版、校对和发布 (采访由小王完成)","我负责排版、校对和发布",""),
        ("公众号分工边界不明","","我负责排版采访由小王负责","",""),
        ("公众号多行补充","排版","采访待确认;我负责校对\n撰稿；老师审核","排版；我负责校对",""),
        ("公众号阅读数据","","我整理了1,200条记录,采访分工不清楚","我整理了1,200条记录",""),
        ("公众号未确认","","排版，暂不确定是谁负责采访","",""),
    ]:
        click("成长首页")
        page.get_by_role("button",name="配置 AI").click()
        vendor.select_option("")
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{model.server_port}/v1")
        page.get_by_label("模型名称").fill("fixture")
        page.get_by_label("API Key").fill("test-only")
        click("启用 AI")
        box.fill("帮社团做了公众号")
        send.click()
        work_question.wait_for()
        if pick:
            click(pick)
        page.locator("#survey-work").get_by_role("button",name="其他").click()
        page.get_by_label("其他回答").fill(note)
        before_requests=len(ai_requests)
        page.get_by_role("button",name="AI 已启用").click()
        click("清除 AI 配置")
        page.get_by_text("配置 AI").wait_for()
        before_calls=len(Fixture.calls)
        click("本地整理草稿")
        click("核对新经历")
        assert page.get_by_label("我具体").input_value()==mine, title
        assert page.get_by_label("团队成果").input_value()==team, title
        page.get_by_label("标题").fill(title)
        click("保存经历")
        page.locator("dialog").wait_for(state="detached")
        page.reload()
        click("简历素材")
        saved=next(r for r in records() if r["title"]==title)
        assert note in saved["body"] and saved["mine"]==mine and saved["team"]==team
        choice=page.get_by_role("checkbox",name="选择"+title,exact=True)
        if mine:
            choice.check()
            assert page.locator("pre").inner_text()==title+"\n• "+mine
        else:
            expect(choice).to_be_disabled()
            expect(page.locator("pre")).to_have_count(0)
        assert len(Fixture.calls)==before_calls
        assert len(ai_requests)==before_requests

    # 确认保存的分工能作为岗位证据进入简历，不带入其他人的采访。
    response=page.request.post(start.ORIGIN+"/jobs",headers={"Origin":start.ORIGIN,"X-Library":start.locations.version},
                               data={"title":"社团编辑","duties":"图文排版"})
    assert response.ok
    click("岗位库")
    click("人岗匹配")
    evidence=page.get_by_label("公众号英文逗号",exact=True)
    evidence.click()
    expect(evidence).to_be_checked()
    rid=next(r["id"] for r in records() if r["title"]=="公众号英文逗号")
    page.get_by_label("关联经历 图文排版").select_option(str(rid))
    expect(page.locator(".matchCard blockquote")).to_have_text("公众号英文逗号 我负责排版",use_inner_text=True)
    click("预览简历素材")
    expect(page.locator(".matchPop blockquote")).to_have_text("公众号英文逗号 我负责排版",use_inner_text=True)
    click("制作岗位简历")
    click("编辑岗位稿")
    expect(page.get_by_label("简历表述 1",exact=True)).to_have_value("我负责排版")
    assert len(ai_requests)==before_requests and len(Fixture.calls)==before_calls

    def fake_codex(args,**kw):
        if args[1:] == ["login","status"]:
            return adapter.subprocess.CompletedProcess(args,0,b"",b"Logged in using ChatGPT")
        assert "--ephemeral" in args and "read-only" in args and "test-only" not in str(kw["input"])
        assert "OPENAI_API_KEY" not in kw["env"]
        assert args[args.index("--model")+1]=="gpt-6.2-sol"
        assert 'model_reasoning_effort="high"' in args
        for part in ("帮社团做了公众号","你在公众号负责什么？","负责排版","工业设计","2028-06"):
            assert part in kw["input"].decode()
        Path(args[args.index("--output-last-message")+1]).write_text(json.dumps(dict(
            question="",title="公众号",mine="排版",team="",skills=[],polished="完成社团公众号排版。")))
        return adapter.subprocess.CompletedProcess(args,0,b'{"type":"turn.completed","usage":{"input_tokens":12,"output_tokens":8}}')
    import io,time
    class Stream(io.BytesIO):
        def __iter__(self):
            yield b'{"type":"error","message":"Reconnecting... 2/5"}\n'
            time.sleep(1.6)
            yield b'{"type":"turn.completed","usage":{"input_tokens":12,"output_tokens":8}}\n'
    class Process:
        def __init__(self,args,**kw):
            class Input(io.BytesIO):
                def close(self):
                    if not self.closed:
                        fake_codex(args,input=self.getvalue(),env=kw["env"])
                    super().close()
            self.stdin,self.stdout,self.stderr=Input(),Stream(),io.BytesIO()
        def wait(self,timeout=None):return 0
        def poll(self):return 0
    with patch.object(start.shutil,"which",return_value="/mock/codex"),patch.object(adapter.subprocess,"run",fake_codex),patch.object(adapter.subprocess,"Popen",Process):
        page.reload()
        page.get_by_role("button",name="配置 AI").click()
        vendor.select_option("")
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{model.server_port}/v1")
        page.get_by_label("模型名称").fill("fixture")
        page.get_by_label("API Key").fill("test-only")
        click("启用 AI")
        box.fill("帮社团做了公众号")
        send.click()
        work_question.wait_for()
        page.locator("#survey-work").get_by_role("button",name="其他").click()
        page.get_by_label("其他回答").fill("负责排版")
        page.get_by_role("button",name="AI 已启用").click()
        click("本机 Codex")
        page.get_by_label("模型版本").select_option("gpt-6-luna")
        click("启用 AI")
        picker=page.get_by_label("当前模型")
        expect(picker).to_have_value("gpt-6-luna")
        picker.select_option("gpt-6.2-sol")
        expect(picker).to_have_value("gpt-6.2-sol")
        page.get_by_label("思考强度").select_option("high")
        expect(page.get_by_label("思考强度")).to_have_value("high")
        assert "key" not in json.loads(cfg.read_text())
        click("基本资料")
        page.get_by_label("允许 AI 参考基本资料").check()
        click("保存资料")
        page.locator("dialog").wait_for(state="detached")
        assert page.get_by_label("其他回答").input_value()=="负责排版"
        click("预览经历草稿")
        page.get_by_role("progressbar").wait_for()
        page.get_by_text("Codex 正在重连 2/5").wait_for()
        page.get_by_text("1 秒",exact=True).wait_for()
        page.get_by_text("完成社团公众号排版。",exact=True).wait_for()
        assert "120 tokens" in page.locator(".meter").inner_text()
        click("设置")
        page.get_by_role("button",name="API Key",exact=True).click()
        assert names.input_value()==""
        assert vendor.input_value()=="https://api.openai.com/v1"
    # Exercise real HTTP, SQLite and filesystem I/O with a simulated native picker.
    page.locator(".storage summary").click()
    old=start.DB
    before=start.read_profile()
    snapshot=records()
    assert snapshot and before
    with storage.closing(storage.open_db(old)) as db, db:
        db.execute("INSERT OR IGNORE INTO record_history VALUES(?,?,?,?)",
                   (snapshot[0]["id"],123,"fixture",json.dumps(snapshot[0])))
    saved_version=start.locations.version
    # The native picker resolves Windows short names before returning the target.
    destination=Path(tmp).resolve()/"中文 资料"
    destination.mkdir()
    exports=Path(tmp).resolve()/"导出 空格"
    exports.mkdir()
    with patch.object(storage,"choose_folder",return_value=str(destination)):
        click("更改资料位置")
        click("取消更改")
        assert not (destination/"records.db").exists()
        click("更改资料位置")
        click("确认迁移")
        page.get_by_text("已切换资料库",exact=False).wait_for()
    assert start.DB==destination/"records.db" and old.exists() and start.read_profile()==before
    assert records()==snapshot and not (destination/"model.json").exists()
    assert cfg.is_file() and start.locations.config==cfg
    assert storage.Locations(old).db==start.DB
    start.DB=old
    start.locations=None
    start.init_db()
    assert start.DB==destination/"records.db" and records()==snapshot and start.read_profile()==before
    page.reload()
    page.get_by_role("button",name="本地存储",exact=True).click()
    page.locator(".storage summary").click()
    with storage.closing(storage.open_db(start.DB)) as db:
        assert db.execute("SELECT count(*) FROM record_history WHERE version=123").fetchone()==(1,)
    stale=page.request.post(start.ORIGIN+"/profile",headers={"Origin":start.ORIGIN,"X-Library":saved_version},data={})
    assert stale.status==409 and start.read_profile()==before
    with patch.object(storage,"choose_folder",return_value=str(old.parent)):
        click("更改资料位置")
        click("确认迁移")
        page.get_by_text("已有数据库",exact=False).wait_for()
    assert start.DB.parent==destination
    with patch.object(storage,"choose_folder",return_value=str(exports)):
        click("选择导出文件夹")
        click("确认更改")
        page.get_by_text("已更新导出位置",exact=False).wait_for()
    for width in (360,1280):
        page.set_viewport_size({"width":width,"height":800})
        assert page.locator("dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        click("导出经历 JSON")
        page.get_by_text("已导出 A-经历-",exact=False).wait_for()
    files=list(exports.glob("*.json"))
    assert len(files)==2 and all(json.loads(f.read_text(encoding="utf8"))==snapshot for f in files)
    assert storage.Locations(old).export==exports
    click("恢复浏览器下载")
    click("确认更改")
    page.get_by_text("已更新导出位置",exact=False).wait_for()
    assert storage.Locations(old).export is None
    # Simulate lost media and recover the verified database without creating a blank one.
    offline=Path(tmp).resolve()/"offline"
    destination.rename(offline)
    page.reload()
    page.get_by_text("资料库暂时不可用").wait_for()
    assert not destination.exists()
    with patch.object(storage,"choose_folder",return_value=str(offline)):
        click("选择已有资料库")
        click("确认更改")
        page.get_by_text("成长首页",exact=True).first.wait_for(state="attached")
    assert start.DB.parent==offline and records()==snapshot
    for failure in (PermissionError(),OSError(storage.errno.ENOSPC,"fixture")):
        with patch.object(storage,"choose_folder",return_value=str(destination.parent)):
            token=start.locations.preview("database",False)["token"]
        with patch.object(storage.os,"replace",side_effect=failure):
            try:
                start.locations.apply(token)
            except OSError as error:
                assert "权限" in storage.storage_message(error) or "空间" in storage.storage_message(error)
            else:
                raise AssertionError("missing write failure")
        assert not (Path(tmp)/"records.db").exists()
        assert storage.Locations(old).db==start.DB and records()==snapshot
    model.shutdown()
    with patch.object(adapter.subprocess,"run",return_value=adapter.subprocess.CompletedProcess([],0,b"",b"Logged in using an API key")) as mock:
        with patch.object(adapter.shutil,"which",return_value="/mock/codex"):
            assert "未确认" in adapter.generate({"provider":"codex"})["error"]
            assert mock.call_count==1
    model.server_close()
    print("PASS")
    browser.close()
    server.shutdown()
    server.server_close()
