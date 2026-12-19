"""Capture the local production build using only in-memory fixtures, without a server."""
import re
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
ORIGIN = "https://preview.invalid"
DEMO = dict(id=1, title="校园读书会", kind="活动", date="2026-10-10",
            body="和同学组织校园读书会，我负责设计报名表和整理反馈。",
            mine="设计报名表和整理反馈", team="举办一次读书会", skills="活动策划",
            polished="设计活动报名表，汇总参与者的反馈并整理改进建议。")
FIXTURES = {"/storage": {"available": True, "version": "fixture"},
            "/profile": {}, "/config": {}, "/records": [DEMO]}
PAGES = [("成长首页", "home"), ("经历库", "library"), ("简历素材", "resume")]


def serve(route):
    request = route.request
    url = urlsplit(request.url)
    if request.method != "GET" or url.scheme != "https" or url.netloc != "preview.invalid":
        return route.abort()
    if url.path in FIXTURES:
        return route.fulfill(json=FIXTURES[url.path])
    if url.path == "/":
        path = DIST / "index.html"
    elif re.fullmatch(r"/(?:assets/[\w.-]+\.(?:js|css|svg|png|webp)|trail\.svg)", url.path):
        path = DIST / url.path[1:]
    else:
        return route.abort()
    if not path.resolve().is_relative_to(DIST) or not path.is_file():
        return route.abort()
    route.fulfill(path=path)


def capture(browser, width, height, folder):
    context = browser.new_context(viewport={"width": width, "height": height},
                                  service_workers="block", reduced_motion="reduce", locale="zh-CN")
    context.route("**/*", serve)
    context.route_web_socket("**/*", lambda socket: socket.close())
    page = context.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda _: errors.append("页面脚本异常"))
    page.goto(ORIGIN)
    for label, slug in PAGES:
        page.locator("nav").get_by_role("button", name=label, exact=True).click()
        page.locator("header").get_by_text(label, exact=True).wait_for()
        page.get_by_text(DEMO["title"], exact=True).wait_for()
        if slug == "resume":
            page.get_by_role("checkbox", name="选择"+DEMO["title"]).check()
            page.locator("pre").wait_for()
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            raise RuntimeError(f"{width}px {label} 页面超出屏幕宽度")
        page.screenshot(path=folder/f"{slug}-{width}.png", full_page=True, animations="disabled")
        if errors:
            raise RuntimeError(f"{width}px {label} 页面脚本异常")
    context.close()


def main():
    if not (DIST / "index.html").is_file():
        raise SystemExit("请先在项目根目录运行 npm run build。")
    runtime = ROOT / ".trellis" / ".runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    folder = runtime / ("preview-" + uuid4().hex[:12])
    folder.mkdir()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for size in [(360, 800), (1280, 850)]:
            capture(browser, *size, folder)
        browser.close()
    print("已生成 6 张虚构资料预览，仅保存在本机", folder.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
