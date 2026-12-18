"""Isolated end-to-end resume, version, privacy and actual Chromium PDF checks."""
import http.client
import json
import os
from contextlib import closing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
from unittest.mock import patch
from playwright.sync_api import expect,sync_playwright

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
preview=root/".trellis"/".runtime"/"resume-preview"
preview.mkdir(parents=True,exist_ok=True)

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    os.environ["A_DATA_DIR"]=tmp
    import start
    import storage
    import matching
    import resume_pdf
    start.init_db()
    with closing(storage.open_db(start.DB)) as db, db:
        db.execute("DROP TABLE resumes")
        storage.verify(db)
    start.init_db()
    server=start.LocalServer((start.HOST,0),start.Handler)
    start.PORT=server.server_port
    start.ORIGIN=f"http://{start.HOST}:{start.PORT}"
    threading.Thread(target=server.serve_forever,daemon=True).start()
    headers={"Origin":start.ORIGIN,"X-Library":start.locations.version,"Content-Type":"application/json"}
    def post(data,path="/resumes",status=200):
        with closing(http.client.HTTPConnection(start.HOST,start.PORT,timeout=45)) as conn:
            conn.request("POST",path,json.dumps(data).encode(),headers)
            response=conn.getresponse()
            assert response.status==status,(path,response.status)
            return json.loads(response.read())
    source="访谈 6 名同学，绘制报名页原型。"
    rec=dict(title="校园读书会报名工具",mine=source,team="团队收到 80 份报名表",body="虚构记录",date="2026-10-10",kind="项目")
    post(rec,"/records")
    post(dict(rec,title="市集数据报表",mine="整理订单表，使用 SQL 制作渠道周报。"),"/records")
    post(dict(title="数据实习生",company="青禾科技"),"/jobs")
    job=post(dict(title="产品实习生",company="云帆教育",duties="用户访谈与原型设计",notes="私人备注"),"/jobs")
    key=matching.requirements(job)[0]["key"]
    post(dict(action="select",key=1,recordVersion=1,value=True,version=0),"/matching")
    post(dict(action="answer",key=key,value=1,job=2,jobVersion=1,version=1),"/matching")
    browser=pw.chromium.launch()
    page=browser.new_page(viewport={"width":1280,"height":900},accept_downloads=True)
    page.set_default_timeout(10000)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def click(label):
        page.get_by_role("button",name=label,exact=True).last.click()
    def field(label):
        return page.locator(".cvStudio").get_by_label(label,exact=True)
    def capture(width):
        page.set_viewport_size({"width":width,"height":900})
        expect(page.locator(".cvCanvas")).to_contain_text("单页")
        page.locator(".cvStudio").evaluate("d=>d.scrollTop=0")
        assert page.locator(".cvStudio").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
        page.screenshot(path=preview/f"studio-{width}.png")
    page.goto(start.ORIGIN)
    click("跳过")
    click("岗位库")
    click("人岗匹配")
    click("预览简历素材")
    click("制作岗位简历")
    expect(field(rec["title"])).to_be_checked()
    expect(field("市集数据报表")).not_to_be_checked()
    click("编辑岗位稿")
    field("姓名").fill("小林")
    field("联系方式").fill("虚构联系方式小林")
    field("教育背景").fill("青岚大学 · 信息管理与信息系统 · 本科")
    field("本人角色 1").fill("产品设计")
    field("起止时间 1").fill("2026.03 — 2026.05")
    field("相关技能").fill("用户访谈 / 交互原型")
    expect(page.get_by_role("button",name="另存版本")).to_be_disabled()
    page.locator(".cvCard input[type=checkbox]").check()
    click("另存版本")
    expect(page.locator(".cvBar")).to_contain_text("V1")
    old=post(dict(action="history",job=2,number=1))
    assert old["parts"][0]["mine"]==source
    previewBody=page.frame_locator(".cvSheet iframe").locator("body")
    expect(previewBody).to_contain_text("小林")
    expect(previewBody).not_to_contain_text("80 份")
    click("1　选素材")
    capture(1280)
    capture(360)
    click("编辑岗位稿")
    field("简历表述 1").fill("整理 6 名同学的访谈内容，绘制报名页原型。")
    page.locator(".cvCard input[type=checkbox]").check()
    click("另存版本")
    expect(page.locator(".cvBar")).to_contain_text("V2")
    assert post(dict(action="history",job=2,number=1))==old
    post(dict(action="draft",job=2,revision=0,draft=old),status=409)
    field("切换简历岗位").select_option("1")
    expect(field("市集数据报表")).not_to_be_checked()
    field("市集数据报表").check()
    click("保存草稿")
    expect(page.locator(".cvStudio")).to_contain_text("草稿已保存")
    field("切换简历岗位").select_option("2")
    click("历史版本")
    click("载入 V1")
    expect(field("简历表述 1")).to_have_value(source)
    click("导出 PDF")
    with page.expect_download(timeout=40000) as download:
        click("下载 PDF")
    pdf=preview/"sample.pdf"
    download.value.save_as(pdf)
    assert pdf.read_bytes().startswith(b"%PDF")
    import re
    assert len(re.findall(rb"/Type\s*/Page\b",pdf.read_bytes()))==1
    long_doc=dict(old,compact=True,plain=True,parts=[dict(old["parts"][0],title="很长的标题"*20,text="项目总结与调研情况。" * 550)])
    with patch.object(resume_pdf,"make",side_effect=storage.StorageError("模拟生成失败")):
        assert post(dict(action="export",job=2,number=1),status=503).get("error")
    click("退出简历工作台")
    cfg=start.save_config(dict(enabled=True,provider="api",base="https://mock.invalid/v1",model="fixture",key="test-only"))
    folder=Path(tmp).resolve()/"文档"
    folder.mkdir()
    with patch.object(storage,"choose_folder",return_value=str(folder)):
        choice=post({"kind":"export"},"/storage/select")
        post(dict(confirmed=True,token=choice["token"]),"/storage/apply")
    destination=Path(tmp).resolve()/"迁移"
    destination.mkdir()
    with patch.object(storage,"choose_folder",return_value=str(destination)):
        choice=post({"kind":"database"},"/storage/select")
        post(dict(confirmed=True,token=choice["token"]),"/storage/apply")
    post(dict(action="load"),status=409)
    headers["X-Library"]=start.locations.version
    data=post(dict(action="load",job=2))
    assert data["draft"]["parts"][0]["text"]!=source
    assert post(dict(action="load",job=1))["draft"]["parts"][0]["id"]==2
    assert len(post(dict(action="impact",record=1)))==3
    export=dict(action="export",job=2,number=2,toFolder=True)
    post(dict(export,folder="stale"),status=409)
    export["folder"]=str(folder)
    first=post(export)
    second=post(export)
    assert first!=second and (folder/first["name"]).read_bytes().startswith(b"%PDF")
    with patch.object(resume_pdf,"write",side_effect=PermissionError()):
        assert post(export,status=503).get("error")
    assert post(dict(action="load",job=2))["draft"]==data["draft"]
    page.reload()
    click("简历素材")
    click("制作岗位简历")
    click("编辑岗位稿")
    with patch("model.http.client.HTTPSConnection") as client:
        conn=client.return_value
        response=conn.getresponse.return_value
        response.status=200
        def reply(text):
            response.read.return_value=json.dumps({"choices":[{"message":{"content":json.dumps({"text":text})}}]}).encode()
        click("AI 改写")
        click("取消")
        assert not conn.request.called
        reply("访谈 60 人")
        click("AI 改写")
        click("确认发送")
        expect(page.locator(".cvPopup")).to_contain_text("未通过校验")
        reply("根据 6 名同学的访谈反馈，绘制报名页原型。")
        click("确认发送")
        click("核对并采用")
        expect(page.get_by_role("button",name="另存版本")).to_be_disabled()
        assert conn.request.call_count==2
        payload=json.loads(conn.request.call_args.args[2])
        assert json.loads(payload["messages"][1]["content"])==dict(contribution=source,requirement=job["duties"])
        page.locator(".cvCard input[type=checkbox]").check()
        click("保存草稿")
        expect(page.locator(".cvStudio")).to_contain_text("草稿已保存")
    click("退出简历工作台")
    post(dict(rec,id=1,version=1,mine="已修改的来源"),"/records")
    click("制作岗位简历")
    expect(page.locator(".cvStudio")).to_contain_text("来源已更新")
    expect(page.get_by_role("button",name="另存版本")).to_be_disabled()
    assert post(dict(action="history",job=2,number=1))==old
    assert not errors,errors
    browser.close()
    server.shutdown()
    server.server_close()
    print("Resume browser PASS")

many=resume_pdf.make(resume_pdf.render(long_doc))
assert len(re.findall(rb"/Type\s*/Page\b",many))>1
print("Multipage PASS")
