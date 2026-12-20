"""One fictional student, blank database, browser UI only, no model calls."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

with TemporaryDirectory() as tmp, sync_playwright() as pw:
    os.environ["A_DATA_DIR"] = tmp
    import start

    start.init_db()
    server = start.LocalServer((start.HOST, 0), start.Handler)
    start.PORT = server.server_port
    start.ORIGIN = f"http://{start.HOST}:{start.PORT}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch()
    width = int(sys.argv[1]) if len(sys.argv)>1 else 1280
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.set_default_timeout(10000)
    failures = []
    page.on("pageerror", lambda e: failures.append(str(e)))
    page.on("request", lambda r: failures.append("unexpected model or external request")
            if not r.url.startswith(start.ORIGIN + "/") or
            r.url.split("/")[-1] in ("ai", "rewrite", "parse", "suggest") else None)

    def click(label):
        page.get_by_role("button", name=label, exact=True).last.click()

    def field(label):
        return page.get_by_label(label, exact=True)

    preview = root/".trellis"/".runtime"/"applications-preview"
    preview.mkdir(exist_ok=True, parents=True)

    def capture(name):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.locator("dialog[open]").last.evaluate("d=>d.scrollWidth<=d.clientWidth+1")
        page.screenshot(path=preview/f"{name}-{width}.png")

    page.goto(start.ORIGIN)
    click("跳过")
    expect(page.locator("dialog")).to_have_count(0)
    field("经历描述").fill("参加比赛，团队收回120份问卷")
    expect(field("经历描述")).to_have_value("参加比赛，团队收回120份问卷")
    if width <= 400:
        click("发送")
    else:
        field("经历描述").press("Enter")
    field("回答问题").fill("清洗问卷")
    field("回答问题").press("Enter")
    click("跳过这个问题")
    click("核对经历")
    expect(page.get_by_label("我具体")).to_have_value("清洗问卷")
    click("保存经历")
    expect(page.get_by_text("最近记录")).to_be_visible()
    click("添加岗位")
    field("岗位名称（必填）").fill("用户研究实习生")
    field("公司").fill("云帆教育")
    page.locator(".jobForm summary").click()
    field("岗位职责").fill("处理问卷数据")
    click("保存岗位")
    click("人岗匹配")
    field("参加比赛").click()
    expect(field("参加比赛")).to_be_checked()
    field("关联经历 处理问卷数据").select_option("1")
    expect(page.locator(".match")).to_contain_text("已确认个人贡献")
    click("预览简历素材")
    click("制作岗位简历")
    expect(page.locator(".cvStudio").get_by_label("参加比赛", exact=True)).to_be_checked()
    click("编辑岗位稿")
    field("姓名").fill("小林")
    click("另存版本")
    expect(page.locator(".cvBar")).to_contain_text("V1")
    click("导出 PDF")
    with page.expect_download(timeout=40000) as download:
        click("下载 PDF")
    assert download.value.path().read_bytes().startswith(b"%PDF-")
    click("用此版本记录投递")
    expect(field("投递岗位")).to_have_value("1")
    expect(field("所用简历")).to_have_value("1")
    expect(field("所用简历")).to_be_disabled()
    capture("register")
    click("取消")
    click("用此版本记录投递")
    expect(field("投递岗位")).to_be_visible()
    expect(page.locator(".apDuplicate")).to_have_count(0)
    field("下一步").fill("确认面试时间")
    field("当前进度").select_option("面试")
    field("跟进日期").fill(field("投递日期").input_value())
    click("保存投递")
    expect(page.locator(".cvStudio")).to_contain_text("已记录投递")
    click("退出简历工作台")
    expect(page.locator("dialog[open]")).to_have_count(0)
    click("成长首页")
    expect(page.locator(".workRow")).to_contain_text("确认面试时间")
    expect(page.locator(".workActions")).to_contain_text("云帆教育")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    expect(page.locator("[role=status]")).to_have_count(0)
    page.screenshot(path=preview/f"home-{width}.png")
    click("更新")
    expect(field("当前进度")).to_have_value("面试")
    click("取消")
    click("成长首页")
    page.locator(".workStats").get_by_text("面试中").click()
    expect(page.get_by_role("button",name="面试",exact=True)).to_have_attribute("aria-pressed","true")
    expect(page.locator(".apRow")).to_have_count(1)
    click("记录投递")
    field("投递岗位").select_option("1")
    field("所用简历").select_option("1")
    expect(page.locator(".apDuplicate")).to_be_visible()
    page.once("dialog",lambda d:d.dismiss())
    click("保存投递")
    expect(field("所用简历")).to_be_visible()
    page.once("dialog",lambda d:d.accept())
    click("取消")
    expect(page.locator(".apRow")).to_have_count(1)
    click("查看简历 V1")
    body = page.frame_locator(".apList iframe").locator("body")
    expect(body).to_contain_text("清洗问卷")
    expect(body).not_to_contain_text("120")
    page.keyboard.press("Escape")
    click("练习面试")
    expect(field("本人经历")).to_have_value("清洗问卷")
    expect(field("岗位要求")).to_have_value("处理问卷数据")
    click("开始练习")
    expect(page.locator(".practice h3")).to_contain_text("核对数据")
    field("面试回答").fill("我对照答题时间复核重复提交。")
    capture("question")
    click("回答并复盘")
    page.locator(".practice summary").last.click()
    click("加入复盘草稿")
    click("保存练习")
    expect(page.locator(".practice")).to_contain_text("已保存到本机")
    page.reload()
    click("投递管理")
    click("练习面试")
    page.locator(".savedPractice summary").click()
    click("查看复盘")
    expect(field("复盘草稿")).to_have_value("我对照答题时间复核重复提交。")
    expect(page.locator(".practice [role=status]")).to_have_css("position","static")
    capture("review")
    click("核对新经历")
    page.locator("dialog").get_by_label("标题").fill("复核问卷记录")
    page.get_by_label("我具体").fill("对照答题时间复核重复提交")
    click("保存经历")
    expect(page.locator("dialog")).to_have_count(1)
    expect(field("复盘草稿")).to_have_value("我对照答题时间复核重复提交。")
    page.keyboard.press("Escape")
    expect(page.locator("dialog")).to_have_count(0)
    click("经历库")
    expect(page.locator("article")).to_contain_text("复核问卷记录")
    expect(page.locator("article")).to_contain_text("参加比赛")
    assert not failures, failures
    browser.close()
    server.shutdown()
    server.server_close()
    print("Journey PASS",width)
