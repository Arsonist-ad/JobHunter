"""JobHunter 开工助手。仅显式参数会同步、安装或创建本机身份。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

import review_inbox

ROOT = Path(__file__).resolve().parents[1]
HOST = "github.com"
TRUSTED = {prefix+"Arsonist-ad/JobHunter"+suffix
           for prefix in (f"https://{HOST}/", f"git@{HOST}:", f"ssh://git@{HOST}/")
           for suffix in ("", ".git")}
NPM = "npm.cmd" if os.name == "nt" else "npm"
VENV = Path(".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")


class Blocked(Exception):
    """Only fixed, safe messages may be shown to the agent."""


def execute(*args, timeout=30, error="无法完成检查。", optional=False):
    try:
        result = subprocess.run(args, cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=timeout, encoding="utf8", errors="replace",
                                env={**os.environ, "GIT_TERMINAL_PROMPT":"0",
                                     "GCM_INTERACTIVE":"never", "GIT_OPTIONAL_LOCKS":"0","LC_ALL":"C"})
    except (OSError, subprocess.TimeoutExpired):
        if optional:
            return None
        raise Blocked(error) from None
    if result.returncode:
        if optional:
            return None
        raise Blocked(error)
    return result.stdout.strip()


def git(*args, **kwargs):
    return execute("git", *args, **kwargs)


def branch():
    return git("symbolic-ref", "--quiet", "--short", "HEAD", optional=True)


def trusted():
    return git("remote","get-url","origin",optional=True) in TRUSTED


def pending():
    if git("status","--porcelain","--untracked-files=normal"):
        return True
    for flag in ("MERGE_HEAD","REBASE_HEAD","CHERRY_PICK_HEAD","REVERT_HEAD",
                 "rebase-merge","rebase-apply","sequencer","BISECT_START"):
        if (ROOT/git("rev-parse","--git-path",flag)).exists():
            return True
    return False


def sync():
    if not trusted():
        print("来源未核实，未联网或改动。请 Agent 核对原仓库与个人副本。")
        return False
    # Explicit refspec prevents pulling into local heads; never prune user branches.
    if git("fetch","--no-tags","--no-recurse-submodules","origin",
           "+refs/heads/*:refs/remotes/origin/*",timeout=30,optional=True) is None:
        print("离线或读取失败，无法确认远端版本。保留本地工作，请检查网络、代理或授权。审核反馈未核实。")
        return False
    name = branch()
    # Review availability never changes Git's safety checks or sync result.
    for line in review_inbox.check(execute, name):
        print(line)
    if not name or pending():
        print("有未提交内容、未完成操作或未处于分支上。已获取远端信息，保留现场。")
        return False
    ref = "refs/remotes/origin/"+name
    if git("rev-parse","--symbolic-full-name","@{u}",optional=True) != ref:
        print("没有同名跟踪分支。新任务可继续本地开发，接手旧任务需先核对负责人。")
        return False
    # A deleted remote branch can still have a local tracking ref. Only trust fetched tips.
    tip = git("rev-parse","--verify",ref,optional=True)
    fetched = (ROOT/git("rev-parse","--git-path","FETCH_HEAD")).read_bytes()
    if not tip or not any(line.startswith(tip.encode()+b"\t") and
                          line.split(b"\t",2)[-1].startswith(("branch '"+name+"' of ").encode())
                          for line in fetched.splitlines()):
        print("远端已无同名分支或无法核实，保留当前版本。")
        return False
    head = git("rev-parse","HEAD")
    if head == tip:
        print("当前分支与远端一致。")
        return True
    if git("merge-base","--is-ancestor",head,tip,optional=True) is None:
        ahead = git("merge-base","--is-ancestor",tip,head,optional=True) is not None
        print("本地有未推送提交，保留原样。" if ahead else "本地和远端已分叉，保留双方版本。")
        return False
    if name != branch() or git("rev-parse","HEAD") != head or pending():
        print("检查期间工作区发生变化，未更新。")
        return False
    git("-c","merge.autoStash=false","merge","--ff-only","--no-autostash",
        "--no-overwrite-ignore",tip,error="无法安全快进，请 Agent 检查本地文件和权限。")
    print("已更新到 "+tip[:10]+"。请重新读取项目指令，另起命令准备依赖。")
    return True


def overlap(planned=()):
    """Compare path names only. A shared path is a prompt to coordinate, not a conflict."""
    base = "refs/remotes/origin/main"
    current = branch()
    if not current or git("rev-parse", "--is-shallow-repository") != "false":
        raise Blocked("当前分支或历史不完整，请核对开放 PR 的改动文件。")
    refs = git("for-each-ref", "--format=%(refname)", "--no-merged="+base,
               "refs/remotes/origin/", error="缺少主线记录，请先核对远端。")
    peers = [ref for ref in refs.splitlines()
             if ref not in ("refs/remotes/origin/"+current, "refs/remotes/origin/HEAD")]
    if not peers:
        return

    def names(*args):
        return set(git(*args).rstrip("\0").split("\0")) - {""}

    def changes(tip):
        return names("diff", "--no-ext-diff", "--name-only", "--no-renames", "-z",
                     base+"..."+tip, "--")

    ours = changes("HEAD") | names("diff", "--name-only", "--no-renames", "-z", "HEAD", "--")
    ours |= names("ls-files", "-z", "--others", "--exclude-standard")
    ours |= {path.replace("\\", "/").removeprefix("./") for path in planned}
    for ref in peers[:20]:
        name = ref.removeprefix("refs/remotes/origin/")
        if not re.fullmatch(r"[\w./-]+", name):
            name = "另一个分支"
        shared = sorted(ours & changes(ref))
        if shared:
            safe = [f for f in shared if re.fullmatch(r"[\w ./-]+", f)]
            print(f"请核对分工：与 {name} 同改 {len(shared)} 个文件。", "、".join(safe[:6]))
        else:
            print(f"本地记录中 {name} 尚未合入，当前未发现同改文件。")
    if len(peers)>20:
        print("仅检查了 20 个分支，请助手补查其余开放 PR。")


def tasks():
    # An ancestry match is a hint only. Squash merges and deleted refs need PR evidence.
    for path in sorted((ROOT/".trellis/tasks").glob("*/task.json")):
        try:
            data = json.loads(path.read_text(encoding="utf8"))
            name = data.get("branch")
            if data.get("status")=="completed" or not name:
                continue
            if not isinstance(name,str) or not re.fullmatch(r"[\w./-]+",name) or name=="main":
                continue
            ref = "refs/remotes/origin/"+name
            merged = git("merge-base","--is-ancestor",ref,"refs/remotes/origin/main",
                         optional=True) is not None
            label = "本地远端记录已包含于主线，待核对归档" if merged else "待核对负责人或 PR"
            print(f"任务 {name} · {label}")
        except (OSError,ValueError,AttributeError):
            print("有任务元数据无法读取，请核对。")


def digest(paths, seed=""):
    h = hashlib.sha256(seed.encode())
    for file in sorted(paths):
        h.update(str(file.relative_to(ROOT)).encode())
        h.update(b"\0")
        h.update(hashlib.sha256(file.read_bytes()).digest())
    return h.hexdigest()


def inputs():
    # Only frontend source files, never personal data or .env.
    paths = list(ROOT.glob("*.js"))+list(ROOT.glob("*.jsx"))+list(ROOT.glob("*.css"))
    paths += [ROOT/"index.html", ROOT/"trail.svg"]
    for folder in ("public","src"):
        paths += [p for p in (ROOT/folder).rglob("*") if p.is_file() and
                  p.suffix in (".js",".jsx",".css",".svg",".html",".ts",".tsx",".png",".webp")]
    return paths


def node_ready():
    return (ROOT/"node_modules/.bin"/("vite.cmd" if os.name=="nt" else "vite")).is_file() and (
        execute(NPM,"ls","--depth=0","--json",optional=True) is not None)


def artifacts():
    return [p for p in (ROOT/"dist").rglob("*")
            if p.is_file() and p.suffix in (".css",".js",".html",".svg")]


def frontend(cache, version, apply):
    lock = digest([ROOT/"package.json",ROOT/"package-lock.json"], version)
    build = digest(inputs(),lock)
    install = cache.get("npm")!=lock or not node_ready()
    output = ROOT/"dist"
    files = artifacts()
    rebuild = (install or cache.get("build")!=build or not (output/"index.html").is_file()
               or cache.get("dist")!=digest(files))
    if not rebuild:
        print("前端依赖和页面均可复用。")
        return
    if not apply:
        print("需核对或安装前端依赖并构建。" if install else "需重新构建页面。")
        return
    if install:
        print("按锁文件准备前端依赖。",flush=True)
        execute(NPM,"ci","--no-audit","--no-fund",timeout=300,
                error="前端依赖安装失败。请检查锁文件、网络、软件源和目录权限。")
        if not node_ready():
            raise Blocked("前端依赖仍不完整，未标记成功。")
        cache["npm"]=lock
    execute(NPM,"run","build",timeout=180,error="前端构建失败，请 Agent 检查构建输出。")
    if not (output/"index.html").is_file():
        raise Blocked("未找到构建产物。")
    cache["dist"]=digest(artifacts())
    cache["build"]=build
    print("页面已构建。")

def test_environment(cache, apply):
    python = ROOT/VENV
    if not python.is_file():
        if not apply:
            print("测试环境尚未准备。")
            return
        if (ROOT/".venv").exists():
            raise Blocked("已有虚拟环境不匹配，保留原目录。请 Agent 核对系统和解释器。")
        execute(sys.executable,"-m","venv",".venv",timeout=120,
                error="创建测试环境失败，请检查 Python venv 支持。")
    version = execute(str(python),"-c",
                      "import sys; assert sys.prefix!=sys.base_prefix and sys.version_info>=(3,10); print(sys.version)",
                      error="测试解释器不可用，请检查本机虚拟环境。")
    key = digest([ROOT/"tests/requirements.txt"],version)
    probe = "import importlib.metadata as m; print(m.version('playwright'))"
    installed = execute(str(python),"-c",probe,optional=True)
    if (not installed or cache.get("pip")!=key or cache.get("playwright")!=installed
            or execute(str(python),"-m","pip","check",optional=True) is None):
        if not apply:
            print("测试依赖需准备或核对。")
            return
        execute(str(python),"-m","pip","install","--disable-pip-version-check","-r",
                "tests/requirements.txt",timeout=300,error="无法安装测试包，请核对 Python 版本和软件源。")
        execute(str(python),"-m","pip","check",error="测试包版本冲突，请检查独立环境。")
        cache["playwright"]=execute(str(python),"-c",probe)
        cache["pip"]=key
    if not apply:
        print("测试包已就绪，浏览器在测试准备时验证。")
        return
    launch = """from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    pw.chromium.launch(timeout=12000).close()
"""
    if execute(str(python),"-c",launch,optional=True) is None:
        execute(str(python),"-m","playwright","install","chromium","--only-shell",
                timeout=360,error="测试浏览器不可用，请核对网络、系统版本与运行库。")
        execute(str(python),"-c",launch,error="浏览器仍不能启动，请 Agent 核对系统依赖。")
    print("测试环境已验证。")


def prepare(apply, tests):
    node = execute("node","--version",error="请 Agent 检查 Node.js 22.12+。")
    match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)",node)
    if not match or tuple(map(int,match.groups())) < (22,12,0):
        raise Blocked("需要 Node.js 22.12 或更新版本。")
    npm = execute(NPM,"--version",error="找不到 npm，请检查 Node.js 安装。")
    cache_file = ROOT/".trellis/.runtime/preflight-v1.json"
    try:
        cache = json.loads(cache_file.read_text(encoding="utf8"))
        if not isinstance(cache,dict):
            cache={}
    except (OSError,ValueError):
        cache={}
    if apply:
        cache_file.parent.mkdir(exist_ok=True,parents=True)
        if any((ROOT/p).is_symlink() for p in ("node_modules",".venv","dist")):
            raise Blocked("依赖或构建目录为链接，需先核对目标。")
    frontend(cache, f"{sys.platform}-{node}-{npm}", apply)
    if tests:
        test_environment(cache,apply)
    if apply:
        with tempfile.NamedTemporaryFile("w",dir=cache_file.parent,delete=False,encoding="utf8") as f:
            json.dump(cache,f)
        os.replace(f.name,cache_file)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--overlap", nargs="*", metavar="FILE", help="按本地远端记录核对当前及计划修改的文件")
    mode.add_argument("--reviews",action="store_true",help="仅查询审核摘要，不同步或安装")
    mode.add_argument("--sync",action="store_true",help="刷新 origin，只读核对审核反馈，安全时仅快进当前跟踪分支")
    mode.add_argument("--prepare",action="store_true",help="按需安装及构建已核对的本地版本")
    parser.add_argument("--tests",action="store_true",help="同时核对或准备测试环境")
    parser.add_argument("--init",action="store_true",help="首次准备时用随机公开代号初始化 Trellis")
    args=parser.parse_args()
    if args.init and not args.prepare:
        parser.error("--init 仅可与 --prepare 搭配")
    if sys.version_info<(3,10):
        raise Blocked("需要 Python 3.10 或更新版本。")
    if git("rev-parse","--is-inside-work-tree",optional=True)!="true":
        raise Blocked("需要 Git 和完整项目仓库，请检查是否仅下载了压缩包。")
    print("当前分支",branch() or "未检出分支","·",git("rev-parse","--short","HEAD"))
    if args.overlap is not None:
        if not trusted():
            raise Blocked("项目来源未核实，请助手核对原仓库。")
        print("仅比较本地远端记录，需对照开放 PR 与任务。")
        overlap(args.overlap)
        return 0
    if args.reviews:
        if not trusted():
            raise Blocked("来源未核实，请助手核对原仓库与个人副本。")
        lines = review_inbox.check(execute, branch())
        for line in lines:
            print(line)
        return 2 if review_inbox.FALLBACK in lines or review_inbox.PARTIAL in lines else 0
    if args.sync:
        ok=sync()
        if trusted():
            try:
                overlap()
            except Blocked:
                print("无法完整比较分工，请手动核对开放 PR。")
        tasks()
        return 0 if ok else 2
    if not trusted():
        raise Blocked("项目来源未核实。请 Agent 核对原仓库，勿自动运行安装脚本。")
    if pending():
        print("本机有未提交内容或正在进行的操作，请保留现场。")
    if args.prepare:
        if not git("check-ignore","--",".trellis/.runtime/preflight-v1.json",optional=True):
            raise Blocked("运行缓存未被 Git 忽略，暂停准备。")
        if not branch() or git("ls-files","-u"):
            raise Blocked("分支或冲突状态待处理，暂停准备。")
        if git("status","--porcelain","--","package.json","package-lock.json",
               "tests/requirements.txt",".npmrc","vite.config.*"):
            raise Blocked("依赖或构建配置有本地修改，请 Agent 审查后单独处理。")
        if args.init:
            execute(sys.executable,"-X","utf8",".trellis/scripts/init_developer.py",
                    "member-"+secrets.token_hex(4),error="协作身份初始化失败，请检查本机写入权限。")
    if execute(sys.executable,"-X","utf8",".trellis/scripts/get_developer.py",optional=True) is None:
        print("尚未识别本机协作代号，可用 --prepare --init 自动生成。")
    if not args.prepare:
        print("仅检查本机，未确认远端版本。")
        tasks()
    prepare(args.prepare,args.tests or not args.prepare)
    return 0


if __name__=="__main__":
    try:
        sys.exit(main())
    except Blocked as exc:
        print("需处理：",exc)
        sys.exit(2)
    except (OSError,ValueError):
        print("检查未完成，请核对本机文件、权限与磁盘空间。")
        sys.exit(2)
