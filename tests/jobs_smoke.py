"""Run against an isolated library with fictional job descriptions only."""
import os
import json
import sqlite3
import sys
import threading
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PREVIEW = ROOT / ".trellis" / ".runtime" / "jobs-preview"
PREVIEW.mkdir(parents=True, exist_ok=True)

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    os.environ["A_DATA_DIR"] = tmp
    import start
    import storage

    start.init_db()
    with closing(sqlite3.connect(start.DB)) as db, db:
        db.execute("DROP TABLE jobs")
        db.execute("INSERT INTO records(payload) VALUES (?)", ('{"title":"旧经历","kind":"项目","body":"虚构测试"}',))
        storage.verify(db)
    start.init_db()
    server = start.LocalServer((start.HOST, 0), start.Handler)
    start.PORT = server.server_port
    start.ORIGIN = f"http://127.0.0.1:{start.PORT}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append(r.method) if not r.url.startswith(start.ORIGIN+"/") or r.url.endswith("/ai") else None)
    page.goto(start.ORIGIN)

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def field(name):
        return page.get_by_label(name, exact=True)

    def jobs():
        return page.request.get(start.ORIGIN+"/jobs").json()

    def capture(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("dialog").evaluate_all("ds=>ds.every(d=>d.scrollWidth<=d.clientWidth)")
        page.screenshot(path=PREVIEW / (name+".png"))

    click("跳过")
    click("岗位库")
    samples = [
        ("社群运营专员", "春芽文化", "校招", "杭州", "面向 2027 届毕业生，有活动运营经历者优先。"),
        ("数据分析实习生", "青禾科技", "暑期实习", "上海", "每周必须到岗 5 天，连续实习两个月。"),
        ("产品实习生", "云帆教育", "日常实习", "北京", "负责用户访谈与原型设计。每周至少到岗 3 天，熟悉 SQL 优先。"),
    ]
    for title, company, kind, city, jd in samples:
        click("新增岗位")
        field("岗位名称（必填）").fill(title)
        field("公司").fill(company)
        field("岗位类型").select_option(kind)
        field("工作地点").fill(city)
        field("招聘原文").fill(jd)
        field("来源链接或渠道").fill("https://example.invalid/jobs")
        if title == "产品实习生":
            page.locator(".jobForm summary").click()
            field("硬性条件").fill("每周至少到岗 3 天")
            field("加分项").fill("熟悉 SQL")
        click("保存岗位")
        page.locator("dialog").wait_for(state="detached")
    click("收藏岗位 产品实习生")
    expect(field("收藏岗位 产品实习生")).to_have_attribute("aria-pressed", "true")
    page.reload()
    click("岗位库")
    expect(page.locator(".jobRow")).to_have_count(3)
    for width in (1280, 360):
        page.set_viewport_size({"width":width, "height":800})
        add = page.get_by_role("button", name="新增岗位", exact=True)
        assert add.evaluate("b=>getComputedStyle(b).color!==getComputedStyle(b).backgroundColor")
        capture(f"jobs-{width}")
        page.get_by_text("产品实习生", exact=True).click()
        expect(page.get_by_text(jd, exact=True)).to_be_visible()
        capture(f"detail-{width}")
        page.keyboard.press("Escape")
    click("只看收藏")
    expect(page.locator(".jobRow")).to_have_count(1)
    click("只看收藏")
    field("筛选岗位类型").select_option("校招")
    expect(page.locator(".jobRow")).to_have_count(1)
    field("搜索岗位或公司").fill("云帆")
    click("清除筛选")
    page.get_by_text("产品实习生", exact=True).click()
    click("编辑岗位")
    field("工作地点").fill("深圳")
    page.route("**/jobs", lambda route: route.fulfill(status=503, json={"error":"模拟写入失败"}))
    click("保存岗位")
    expect(page.get_by_role("alert")).to_contain_text("模拟写入失败")
    expect(field("工作地点")).to_have_value("深圳")
    page.unroute("**/jobs")
    old = jobs()[0]
    click("保存岗位")
    page.locator("dialog").wait_for(state="detached")
    assert jobs()[0]["location"] == "深圳"
    headers = {"Origin": start.ORIGIN, "X-Library": start.locations.version}
    def post(body, path="/jobs"):
        return page.request.post(start.ORIGIN+path, headers=headers, data=body)
    # A stale editor must retain its draft rather than silently adopting a new version.
    page.get_by_text(title, exact=True).click()
    click("编辑岗位")
    field("工作地点").fill("成都")
    assert post(dict(jobs()[0], location="广州")).ok
    click("保存岗位")
    expect(page.get_by_role("alert")).to_contain_text("岗位已修改")
    expect(field("工作地点")).to_have_value("成都")
    assert jobs()[0]["location"] == "广州"
    page.keyboard.press("Escape")
    assert post(old).status == 409
    assert post(dict(old, delete=True)).status == 409
    assert post({"title":"   "}).status == 400
    minimal = post({"title":"  校园助理  "}).json()
    assert minimal["title"] == "校园助理" and minimal["kind"] == "未知"
    assert minimal["company"] == "" and minimal["description"] == ""
    assert post(dict(minimal, delete=True)).ok
    click("新增岗位")
    field("岗位名称（必填）").fill(title)
    field("公司").fill(company)
    click("保存岗位")
    click("仍然保存两条")
    expect(page.locator(".jobRow")).to_have_count(4)
    page.locator(".jobOpen").first.click()
    click("删除岗位")
    click("确认删除岗位")
    expect(page.locator(".jobRow")).to_have_count(3)
    # No real model or external traffic. Even a shared profile must not reach the parser.
    cfg = start.save_config(dict(enabled=True,provider="api",model="fixture",base="https://mock.invalid/v1",key="test-only"))
    payload = dict(revision=cfg["revision"],description=jd,confirmed=True)
    assert post(dict(payload,confirmed=False), "/jobs/parse").status == 400
    assert post(dict(payload,shareProfile=True), "/jobs/parse").status == 400
    assert post(dict(payload,revision="old"), "/jobs/parse").json().get("error")
    page.reload()
    click("岗位库")
    page.get_by_text(title, exact=True).click()
    click("编辑岗位")
    with patch("model.http.client.HTTPSConnection") as transport:
        conn = transport.return_value
        response = conn.getresponse.return_value
        response.status = 200
        def answer(content):
            response.read.return_value = json.dumps({"choices":[{"message":{"content":content}}]}).encode()
        click("AI 解析岗位")
        click("取消")
        assert conn.request.call_count == 0
        # Hold the model reply until the user has explicitly stopped waiting.
        entered, release = threading.Event(), threading.Event()
        def delayed():
            entered.set()
            release.wait(10)
            return response
        conn.getresponse.side_effect = delayed
        answer(json.dumps({"items":[{"field":"preferred","quote":"熟悉 SQL 优先"}]}))
        click("AI 解析岗位")
        click("确认发送原文")
        page.get_by_role("progressbar").wait_for()
        assert entered.wait(5)
        click("取消")
        release.set()
        conn.getresponse.side_effect = None
        expect(page.get_by_role("alert")).to_contain_text("停止等待")
        expect(field("招聘原文")).to_have_value(jd)
        assert conn.request.call_count == 1
        conn.getresponse.side_effect = TimeoutError("mock timeout")
        click("AI 解析岗位")
        click("确认发送原文")
        expect(page.get_by_role("alert")).to_contain_text("未自动重发")
        expect(field("招聘原文")).to_have_value(jd)
        assert conn.request.call_count == 2
        conn.getresponse.side_effect = None
        conn.reset_mock()
        answer("not json")
        click("AI 解析岗位")
        click("确认发送原文")
        expect(page.get_by_role("alert")).to_contain_text("未能核对")
        expect(field("招聘原文")).to_have_value(jd)
        items = [dict(field="required", quote="每周至少到岗 3 天"),
                 dict(field="preferred", quote="熟悉 SQL 优先")]
        answer(json.dumps({"items":items}))
        click("AI 解析岗位")
        click("确认发送原文")
        expect(page.get_by_text("勾选符合原文的要求")).to_be_visible()
        assert conn.request.call_count == 2
        body = json.loads(conn.request.call_args.args[2])
        assert json.loads(body["messages"][1]["content"]) == {"description": jd}
        expect(page.get_by_role("button",name="保存岗位")).to_be_disabled()
        page.get_by_role("checkbox").last.check()
        for width in (360,1280):
            page.set_viewport_size({"width":width,"height":800})
            page.get_by_text("勾选符合原文的要求").evaluate("el=>el.scrollIntoView({block:'start'})")
            capture(f"parse-{width}")
        click("加入已选 · 1")
        expect(field("加分项")).to_have_value("熟悉 SQL")
        field("招聘原文").fill("已替换")
        expect(page.get_by_role("button",name="保存岗位")).to_be_disabled()
        expect(page.get_by_role("button",name="已复核当前原文")).to_be_disabled()
        field("招聘原文").fill(jd+"欢迎申请。")
        click("已复核当前原文")
        field("招聘原文").fill(jd)
        click("已复核当前原文")
        click("保存岗位")
        page.locator("dialog").wait_for(state="detached")
        page.reload()
        click("岗位库")
        page.get_by_text(title, exact=True).click()
        expect(page.locator(".jobEvidence")).to_contain_text("熟悉 SQL 优先")
        page.keyboard.press("Escape")
        assert conn.request.call_count == 2
    before = jobs()
    assert before[0]["extracted"] == items[1:]
    assert before[0]["description"] == jd and before[0]["preferred"] == "熟悉 SQL"
    target = Path(tmp)/"迁移"
    target.mkdir()
    with patch.object(storage, "choose_folder", return_value=str(target)):
        choice = post({"kind":"database"}, "/storage/select").json()
        assert post({"token":choice["token"],"confirmed":True}, "/storage/apply").ok
    assert post({"title":"过期窗口"}).status == 409
    start.init_db()
    # Windows runners may expose TEMP through a short (8.3) path.
    # The folder picker resolves the path before migration. Compare file identity.
    assert start.DB.samefile(target / "records.db"), "wrong migration destination"
    assert jobs() == before, "job data changed during migration"
    assert page.request.get(start.ORIGIN+"/records").json()[0]["title"] == "旧经历"
    assert not errors, errors
    browser.close()
    server.shutdown()
    server.server_close()
    print("JOBS PASS")
