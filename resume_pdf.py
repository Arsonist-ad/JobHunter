"""One escaped, offline HTML template for preview, printing and Chromium export."""
from html import escape
import os
from pathlib import Path
import subprocess
import sys
from threading import BoundedSemaphore
from storage import StorageError

slot = BoundedSemaphore(1)
STYLE = """
@page {size:A4;margin:16mm 17mm}
*{box-sizing:border-box}
body{margin:0;background:white;color:#282c38;font:11pt/1.75 "Microsoft YaHei","Noto Sans CJK SC","WenQuanYi Zen Hei",sans-serif;overflow-wrap:anywhere;--ink:#353764;--edge:#c7c9db}
body.plain{--ink:#111;--edge:#777}
body.compact{font-size:10.5pt;line-height:1.5}
h1,h2,p{margin:0}
h1{font-size:25pt;color:var(--ink);letter-spacing:1px}
h2{font-size:14pt;color:var(--ink);border-bottom:1px solid var(--edge);margin:18pt 0 8pt;break-after:avoid}
.compact h2{margin:10pt 0 5pt}
h2:before{display:inline-block;content:"";height:12pt;border-left:4px solid var(--ink);margin-right:8px;vertical-align:-1px}
.row{display:flex;gap:14px;align-items:baseline;justify-content:space-between;break-after:avoid}
.row>*{min-width:0}
strong{font-size:12pt;color:var(--ink)}
small{font-size:10pt;color:#585b66}
p{white-space:pre-wrap;orphans:2;widows:2}
section{break-inside:avoid;margin-top:10pt}
.compact section{margin-top:6pt}
@media screen{body{padding:16mm 17mm;width:210mm}}
"""


def render(draft):
    esc=escape
    theme=("plain " if draft["plain"] else "")+("compact" if draft["compact"] else "")
    lines=['<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
           """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">""",
           '<title>岗位简历</title><style>'+STYLE+'</style><body class="'+theme+'">',
           '<div class="row"><h1>'+esc(draft["name"])+'</h1><strong>'+esc(draft["target"])+'</strong></div>']
    if draft["contact"].strip():
        lines.append('<p>'+esc(draft["contact"])+'</p>')
    if draft["education"].strip():
        lines.append('<h2>教育背景</h2><p>'+esc(draft["education"])+'</p>')
    if draft["parts"]:
        lines.append('<h2>项目与实践经历</h2>')
    for p in draft["parts"]:
        heading=" · ".join(v for v in [p["title"],p["role"]] if v.strip())
        lines.append('<section><div class="row"><b>'+esc(heading)+'</b><small>'+esc(p["period"])
                     +'</small></div><p>'+esc(p["text"])+'</p></section>')
    if draft["skills"].strip():
        lines.append('<h2>相关技能</h2><p>'+esc(draft["skills"])+'</p>')
    return "".join(lines)+"</body></html>"


def make(document):
    if not slot.acquire(blocking=False):
        raise StorageError("另一个窗口正在生成 PDF，请稍后重试。")
    try:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            # The app can run under system Python while Chromium lives in the project venv.
            python=Path(__file__).resolve().parent/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
            if not python.is_file() or Path(sys.prefix).resolve()==python.parent.parent.resolve():
                raise
            run=subprocess.run([str(python),"-X","utf8",str(Path(__file__).resolve())],
                               input=document.encode(),capture_output=True,timeout=60,check=True)
            if not run.stdout.startswith(b"%PDF-"):
                raise ValueError
            return run.stdout
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page(offline=True,java_script_enabled=False)
                page.set_content(document,timeout=15000)
                return page.pdf(format="A4",prefer_css_page_size=True,print_background=True)
            finally:
                browser.close()
    except Exception:
        raise StorageError("无法生成 PDF。请检查 Playwright 与 Chromium，或使用系统打印另存 PDF。") from None
    finally:
        slot.release()


def write(folder,stem,content):
    if not folder or not folder.is_dir() or folder.resolve()!=folder:
        raise StorageError("导出目录不可用，请重新选择或使用浏览器下载。")
    for i in range(1000):
        name=stem+(f"-{i}" if i else "")+".pdf"
        target=folder/name
        try:
            fd=os.open(target,os.O_WRONLY | os.O_CREAT | os.O_EXCL,0o600)
        except FileExistsError:
            continue
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(content)
        except OSError:
            target.unlink(missing_ok=True)
            raise
        return name
    raise StorageError("同名文件过多，请更换导出目录。")


if __name__ == "__main__":
    sys.stdout.buffer.write(make(sys.stdin.buffer.read().decode("utf8")))
