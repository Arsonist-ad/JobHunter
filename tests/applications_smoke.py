"""Manual applications in a temporary library and Chromium."""
import http.client
import json
import os
from contextlib import closing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
from unittest.mock import patch
from datetime import date, timedelta
from playwright.sync_api import expect,sync_playwright

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
preview=root/".trellis"/".runtime"/"applications-preview"
preview.mkdir(parents=True,exist_ok=True)

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    os.environ["A_DATA_DIR"]=tmp
    import start
    import storage
    start.init_db()
    with closing(storage.open_db(start.DB)) as db, db:
        db.execute("DROP TABLE practice_sessions")
        db.execute("DROP TABLE applications")
        storage.verify(db)
    start.init_db()
    server=start.LocalServer((start.HOST,0),start.Handler)
    start.PORT=server.server_port
    start.ORIGIN=f"http://{start.HOST}:{start.PORT}"
    threading.Thread(target=server.serve_forever,daemon=True).start()
    headers={"Origin":start.ORIGIN,"X-Library":start.locations.version,"Content-Type":"application/json"}
    def post(data,path="/applications",status=200):
        with closing(http.client.HTTPConnection(start.HOST,start.PORT,timeout=45)) as conn:
            conn.request("POST",path,json.dumps(data).encode(),headers)
            response=conn.getresponse()
            assert response.status==status,(path,response.status)
            if status==200:
                return json.loads(response.read())
    job=post(dict(title="产品实习生",company="云帆教育",duties="用户研究"),"/jobs")
    post(dict(title="数据分析实习生",company="青禾科技"),"/jobs")
    post(dict(title="校园项目",mine="访谈同学",team="团队成果",body="虚构经历",date="2026-10-10",kind="项目"),"/records")
    part=dict(id=1,version=1,mine="访谈同学",title="校园项目",sourceTitle="校园项目",checked=True,text="旧版内容")
    doc=dict(name="小林",target="产品实习生",jobVersion=1,parts=[part])
    post(dict(action="version",job=1,revision=0,draft=doc),"/resumes")
    today=date.today()
    before=str(today-timedelta(days=3))
    due=str(today-timedelta(days=1))
    later=str(today+timedelta(days=2))
    item=dict(action="save",job=2,jobVersion=1,number=None,stage="笔试",submitted=before,due=later,next="完成在线笔试")
    for kwargs in [dict(number=1),dict(job=1,number=0),dict(stage="未知"),dict(submitted="2026-02-30"),
                   dict(due="2000-01-01"),dict(next="长"*501),dict(job=True)]:
        post(dict(item,**kwargs),status=400)
    post(dict(item,jobVersion=2),status=409)
    post(item)
    cfg=start.save_config(dict(enabled=True,provider="api",base="https://mock.invalid/v1",model="fixture",key="test-only"))
    payload=dict(revision=cfg["revision"],confirmed=True,requirement="用户研究",excerpt="访谈",answer="")
    for bad in [dict(confirmed=False),dict(profile={}),dict(excerpt=""),dict(answer=None)]:
        assert post(dict(payload,**bad),"/practice/suggest").get("error")
    browser=pw.chromium.launch()
    page=browser.new_page(viewport={"width":1280,"height":900})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.set_default_timeout(7000)
    def click(label):
        page.get_by_role("button",name=label,exact=True).click()
    def field(label):
        return page.get_by_label(label,exact=True)
    def shot(name):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=preview/(name+".png"))
    page.goto(start.ORIGIN)
    click("跳过")
    click("投递管理")
    click("记录投递")
    field("投递岗位").select_option("1")
    field("所用简历").select_option("1")
    field("投递日期").fill(before)
    field("当前进度").select_option("面试")
    field("下一步").fill("整理作品集，确认面试时间")
    field("跟进日期").fill(due)
    click("保存投递")
    cards=page.locator(".apRow")
    expect(cards).to_have_count(2)
    expect(cards.first).to_contain_text("已逾期")
    shot("desktop")
    cards.first.get_by_text("练习面试").click()
    expect(field("岗位要求")).to_have_value("用户研究")
    expect(field("本人经历")).to_have_value("旧版内容")
    field("本人经历").fill("我访谈了几位同学")
    click("开始练习")
    expect(page.locator(".practice h3")).to_contain_text("访谈")
    with patch("model.http.client.HTTPSConnection") as client:
        conn=client.return_value
        response=conn.getresponse.return_value
        response.status=200
        def reply(quote):
            obj=json.dumps({"angle":"ownership","quote":quote})
            response.read.return_value=json.dumps({"choices":[{"message":{"content":obj}}]}).encode()
        click("AI 选题")
        click("取消发送")
        assert not conn.request.called
        reply("独立开发后端")
        click("AI 选题")
        click("确认发送")
        expect(page.locator(".practice")).to_contain_text("本地题目")
        reply("访谈")
        click("AI 选题")
        click("确认发送")
        expect(page.locator(".practice h3")).to_contain_text("访谈」")
        outgoing=json.loads(conn.request.call_args.args[2])
        assert json.loads(outgoing["messages"][1]["content"])==dict(requirement="用户研究",excerpt="我访谈了几位同学",answer="")
    field("面试回答").fill("我们一起整理访谈记录")
    click("保存练习")
    expect(page.get_by_role("status")).to_contain_text("已保存到本机")
    first_practice=post(dict(action="practice",id=2,revision=1))["history"][0]["id"]
    post(dict(action="readPractice",id=1,revision=1,sessionId=first_practice),status=404)
    post(dict(action="deletePractice",id=1,revision=1,sessionId=first_practice),status=404)
    page.reload()
    click("投递管理")
    cards.first.get_by_text("练习面试").click()
    page.locator(".savedPractice summary").click()
    click("继续练习")
    expect(field("面试回答")).to_have_value("我们一起整理访谈记录")
    expect(page.locator(".practice h3")).to_contain_text("访谈」")
    click("回答并追问")
    expect(page.locator(".practice h3")).to_contain_text("团队分工")
    click("跳过本题")
    field("面试回答").fill("我负责整理意见")
    click("回答并复盘")
    expect(page.locator(".practice")).to_contain_text("已答 2 题")
    page.locator(".practice summary").last.click()
    with patch("model.http.client.HTTPSConnection") as client:
        conn=client.return_value
        response=conn.getresponse.return_value
        response.status=200
        reply("访谈")
        page.get_by_text("AI 分析本题",exact=True).last.click()
        click("确认发送")
        expect(page.locator(".practice")).to_contain_text("无法核对引用")
        page.locator(".practice summary").last.click()
        reply("整理意见")
        page.get_by_text("AI 分析本题",exact=True).last.click()
        click("确认发送")
        page.locator(".practice summary").last.click()
        expect(page.locator(".practice")).to_contain_text("针对「整理意见」的建议")
        sent=json.loads(json.loads(conn.request.call_args.args[2])["messages"][1]["content"])
        assert sent["answer"]=="我负责整理意见" and "我们一起" not in str(sent)
    page.get_by_text("加入复盘草稿",exact=True).last.click()
    expect(field("复盘草稿")).to_have_value("我负责整理意见")
    click("另存练习")
    expect(page.get_by_role("status")).to_contain_text("已保存到本机")
    click("返回准备")
    page.locator(".savedPractice summary").click()
    shot("history")
    click("查看复盘")
    expect(field("复盘草稿")).to_have_value("我负责整理意见")
    expect(page.locator(".practice")).to_contain_text("针对「整理意见」的建议")
    click("核对新经历")
    expect(page.locator("dialog").last.locator("textarea").first).to_have_value("我负责整理意见")
    page.keyboard.press("Escape")
    expect(field("复盘草稿")).to_have_value("我负责整理意见")
    page.keyboard.press("Escape")
    expect(cards.first).to_contain_text("已保存 2 次练习")
    page.set_viewport_size({"width":360,"height":800})
    shot("mobile")
    click("待跟进")
    expect(cards).to_have_count(1)
    part["text"]="新版内容"
    post(dict(action="version",job=1,revision=1,draft=doc),"/resumes")
    second=post(dict(item,job=1,number=2))["rows"][0]
    def read_copy(record):
        return post(dict(action="preview",id=record["id"],revision=record["revision"]))["html"]
    first=post(dict(action="load"))["rows"][1]
    assert "旧版内容" in read_copy(first) and "新版内容" not in read_copy(first)
    assert "新版内容" in read_copy(second) and "旧版内容" not in read_copy(second)
    post(dict(action="delete",id=second["id"],revision=second["revision"]))
    assert "旧版内容" in read_copy(first)
    post(dict(id=1,version=1,title="更名岗位",company="新名称"),"/jobs")
    post(dict(id=1,version=2,delete=True),"/jobs")
    click("刷新投递列表")
    expect(cards).to_contain_text("原岗位已删除")
    click("练习面试")
    expect(field("岗位要求")).to_have_value("")
    expect(field("本人经历")).to_have_value("旧版内容")
    assert page.locator("dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
    page.locator(".savedPractice summary").click()
    shot("practice")
    page.once("dialog",lambda d:d.accept())
    click("删除练习 "+str(first_practice))
    expect(page.locator(".savedPractice")).to_contain_text("已保存的练习（1）")
    post(dict(action="readPractice",id=2,revision=1,sessionId=first_practice),status=404)
    retained=post(dict(action="practice",id=2,revision=1))["history"]
    assert len(retained)==1
    snapshot=post(dict(action="readPractice",id=2,revision=1,sessionId=retained[0]["id"]))
    assert snapshot["label"]["number"]==1 and snapshot["goal"]=="用户研究"
    post(dict(action="savePractice",id=2,revision=1,session=dict(snapshot,phase=3)),status=400)
    post(dict(action="savePractice",id=2,revision=1,origin=first_practice,session=snapshot),status=409)
    migrated=Path(tmp)/"with_sessions.sqlite"
    storage.copy_database(start.DB,migrated)
    with closing(storage.open_db(migrated)) as db:
        assert db.execute("SELECT count(*) FROM practice_sessions").fetchone()[0]==1
    page.keyboard.press("Escape")
    click("查看简历 V1")
    body=page.frame_locator(".apList iframe").locator("body")
    expect(body).to_contain_text("旧版内容")
    expect(body).not_to_contain_text("新版内容")
    page.keyboard.press("Escape")
    click("更新进度")
    field("当前进度").select_option("主动结束")
    assert page.locator("dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
    click("保存投递")
    expect(page.locator("dialog")).to_have_count(0)
    click("待跟进")
    expect(cards).to_have_count(0)
    click("全部")
    field("搜索投递").fill("云帆")
    expect(cards).to_have_count(1)
    post(dict(action="delete",id=2,revision=1),status=409)
    click("更新进度")
    field("下一步").fill("保留此输入")
    old=post(dict(action="load"))["rows"][0]
    post(dict(old,action="save",stage="录用"))
    click("保存投递")
    expect(page.get_by_role("alert")).to_contain_text("记录已被修改")
    expect(field("下一步")).to_have_value("保留此输入")
    page.once("dialog",lambda d:d.accept())
    click("取消")
    click("刷新投递列表")
    expect(cards).to_contain_text("录用")
    page.once("dialog",lambda d:d.accept())
    click("删除投递 云帆教育 · 产品实习生")
    expect(cards).to_have_count(0)
    assert post(dict(action="history",job=1,number=1),"/resumes")["parts"][0]["text"]=="旧版内容"
    with closing(storage.open_db(start.DB)) as db:
        assert db.execute("SELECT count(*) FROM practice_sessions").fetchone()[0]==0
    post(dict(item,stage="面试"))
    post(dict(item,job=2,stage="笔试",due=str(today),next="长文本"*150))
    post(dict(title="国际市场与业务拓展"+"超长中文岗位名称"*8,company="青禾科技"),"/jobs")
    post(dict(item,job=3,stage="已投递",due=str(today)))
    field("搜索投递").fill("")
    click("刷新投递列表")
    expect(cards).to_have_count(4)
    click("待跟进")
    expect(cards).to_have_count(2)
    expect(cards.first).to_contain_text("今天")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    headers["X-Library"]="expired"
    post(item,status=409)
    target=Path(tmp)/"copy.sqlite"
    storage.copy_database(start.DB,target)
    with closing(storage.open_db(target)) as db:
        assert db.execute("SELECT count(*) FROM applications").fetchone()[0]==4
        assert db.execute("SELECT count(*) FROM practice_sessions").fetchone()[0]==0
    assert not errors,errors
    browser.close()
    server.shutdown()
    server.server_close()
    print("Applications PASS")
