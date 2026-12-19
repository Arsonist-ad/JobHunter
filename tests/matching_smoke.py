"""Three fictional jobs and an isolated database. No model requests leave this process."""
import json
import http.client
import os
import sys
import threading
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
preview = root/".trellis"/".runtime"/"matching-preview"
preview.mkdir(parents=True,exist_ok=True)

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    os.environ["A_DATA_DIR"] = tmp
    import start
    import storage

    start.init_db()
    with closing(storage.open_db(start.DB)) as db, db:
        db.execute("DROP TABLE matching")
        storage.verify(db)
    start.init_db()
    server = start.LocalServer((start.HOST,0),start.Handler)
    start.PORT = server.server_port
    start.ORIGIN = f"http://{start.HOST}:{start.PORT}"
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser = pw.chromium.launch()
    p = browser.new_page()
    p.set_default_timeout(8000)
    errors = []
    p.on("pageerror",lambda e:errors.append(str(e)))
    headers = {"X-Library":start.locations.version,"Origin":start.ORIGIN}
    # Keep fixture setup and independent readbacks off the browser driver's channel.
    def api(method,path,data=None):
        with closing(http.client.HTTPConnection(start.HOST,start.PORT,timeout=8)) as client:
            client.request(method,path,body=json.dumps(data).encode() if data is not None else None,
                           headers={**headers,"Content-Type":"application/json"})
            response=client.getresponse()
            return response.status,json.loads(response.read())
    def post(path,data,status=200):
        code,body=api("POST",path,data)
        assert code==status,(path,code)
        return body
    def state():
        code,body=api("GET","/matching")
        assert code==200
        return body
    def click(label):
        p.get_by_role("button",name=label,exact=True).first.click()
    def field(label):
        return p.get_by_label(label,exact=True)
    def check(text):
        expect(p.locator(".match")).to_contain_text(text)
    def switch(number):
        field("目标岗位").select_option(str(number))
    def capture(w):
        p.set_viewport_size({"width":w,"height":900})
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.evaluate("window.scrollTo(0,0)")
        p.screenshot(path=preview/f"match-{w}.png",full_page=w>500)

    mine="访谈 6 名同学，绘制报名页原型。"
    record=dict(title="校园读书会",kind="活动",date="2026-10-01",body="组织报名",mine=mine,team="共收到 80 份报名表")
    post("/records",record)
    post("/records",dict(record,title="校刊编辑",mine="整理校刊稿件，校对活动报道。"))
    duty="负责用户访谈与原型设计"
    for job in [
        dict(title="社群运营",kind="校招",required="面向 2027 届毕业生",preferred="有活动运营经历者优先"),
        dict(title="数据实习生",kind="暑期实习",required="每周必须到岗 5 天\n连续实习两个月"),
        dict(title="产品实习生",kind="日常实习",description=duty+"。熟悉 SQL 优先。",
             extracted=[dict(field="duties",quote=duty)],required="每周至少到岗 3 天",
             preferred="熟悉 SQL 优先",notes="私人备注")]:
        post("/jobs",job)
    p.goto(start.ORIGIN)
    click("跳过")
    click("岗位库")
    click("人岗匹配")
    check("还有硬性条件需要确认")
    expect(p.get_by_text("AI 找证据")).to_have_count(0)
    field("每周最多到岗").select_option("3")
    check("已满足列出的硬性条件")
    field("校园读书会").click()
    expect(field("校园读书会")).to_be_checked()
    field("关联经历 "+duty).select_option("1")
    check("已确认个人贡献")
    for w in (1280,360):
        capture(w)
    click("预览简历素材")
    expect(p.locator("dialog")).to_contain_text(mine)
    expect(p.locator("dialog")).not_to_contain_text("80")
    p.keyboard.press("Escape")
    field("校刊编辑").click()
    expect(field("校刊编辑")).to_be_checked()
    field("关联经历 "+duty).select_option("2")
    expect(p.locator(".matchCard blockquote")).to_contain_text("校刊编辑")
    field("关联经历 "+duty).select_option("1")
    expect(p.locator(".matchCard blockquote")).to_contain_text(mine)
    field("校刊编辑").click()
    expect(field("校刊编辑")).not_to_be_checked()
    click("跳过")
    check("仍待确认")
    switch(2)
    check("少 2 天")
    field("最长连续实习").select_option("2")
    check("本人确认最长连续实习 2 个月")
    switch(1)
    check("还有硬性条件需要确认")
    field("毕业届别").select_option("2027")
    check("已满足列出的硬性条件")
    click("暂不符合")
    check("暂不具备")
    check("已满足列出的硬性条件")
    switch(3)
    check("仍待确认")
    post("/matching",dict(version=0,action="fact",key="days",value=5),status=409)
    assert state()["facts"]["days"]==3
    start.save_config(dict(enabled=True,provider="api",model="fixture",base="https://mock.invalid/v1",key="test-only"))
    p.reload()
    click("岗位库")
    click("人岗匹配")
    check("已确认个人贡献")
    expect(field("每周最多到岗")).to_have_value("3")
    click("重新确认")
    check("请选择能证明")
    with patch("model.http.client.HTTPSConnection") as transport:
        conn = transport.return_value
        response = conn.getresponse.return_value
        response.status=200
        response.read.return_value=json.dumps({"choices":[{"message":{"content":'{"indices":[0]}'}}]}).encode()
        click("AI 找证据")
        p.keyboard.press("Escape")
        assert not conn.request.called
        snapshot=state()
        request=dict(confirmed=True,revision=start.read_config()["revision"],version=snapshot["version"],
                     job=3,jobVersion=1,key=snapshot["jobs"][0]["requirements"][0]["key"],selection=[[1,1]])
        for extra in (dict(confirmed=False), dict(selection=[[1,1],[2,1]]), dict(shareProfile=True), dict(version=-1)):
            assert post("/matching/suggest",dict(request,**extra)).get("error")
        assert not conn.request.called
        click("AI 找证据")
        click("确认发送并查找")
        click("确认关联 · 校园读书会")
        check("已确认个人贡献")
        assert conn.request.call_count==1
        message=json.loads(conn.request.call_args.args[2])["messages"][1]["content"]
        assert json.loads(message)==dict(requirement=duty,contributions=[mine])
    destination=Path(tmp).resolve()/"迁移"
    destination.mkdir()
    before=state()
    with patch.object(storage,"choose_folder",return_value=str(destination)):
        token=post("/storage/select",dict(kind="database"))["token"]
        post("/storage/apply",dict(confirmed=True,token=token))
    assert state()==before
    post("/matching",dict(version=before["version"],action="fact",key="days",value=1),status=409)
    headers["X-Library"]=start.locations.version
    post("/records",dict(record,id=1,version=1,mine="新版本"))
    p.reload()
    click("岗位库")
    click("人岗匹配")
    check("原证据已变更")
    click("预览简历素材")
    expect(p.locator("dialog")).not_to_contain_text(mine)
    expect(p.locator("dialog")).not_to_contain_text("新版本")
    assert not errors,errors
    browser.close()
    server.shutdown()
    server.server_close()
    print("Matching browser PASS")
