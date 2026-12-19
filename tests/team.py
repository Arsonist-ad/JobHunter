"""Offline collaboration checks. Only write to a disposable checkout."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from check_public import issues

for path in ["model.json","archive/records.db-wal",".env.local","A-经历-example.json",
             ".trellis/workspace/alice/journal-1.md","private/profile.txt","简历.docx"]:
    assert list(issues(path,b"")),path
assert list(issues("test.py",b"sk-"+b"x"*24))
assert list(issues("sample.txt",b"138"+b"0"*8))
assert list(issues("sample.txt",b"/".join([b"",b"home",b"sample",b"profile"])))
assert list(issues("sample.txt",b"\\".join([b"C:",b"Users",b"example",b"profile"])))
assert not list(issues("demo.txt",b"test-only"))

with TemporaryDirectory() as tmp:
    repo=Path(tmp)/"team"
    repo.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","TRELLIS_","CODEX_"))}
    env["PYTHONUTF8"]="1"

    def run(*args,stdin=""):
        return subprocess.run(args,cwd=repo,env=env,input=stdin,capture_output=True,
                              text=True,encoding="utf8",check=True,timeout=30).stdout.strip()

    run("git","init","-b","main")
    for file in (".gitignore",".trellis/.gitignore",".trellis/config.yaml",".trellis/workflow.md",
                 ".trellis/workspace/index.md",".codex/hooks.json"):
        (repo/file).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(ROOT/file,repo/file)
    for folder in (".trellis/scripts",".trellis/spec",".codex/hooks"):
        shutil.copytree(ROOT/folder,repo/folder,ignore=shutil.ignore_patterns("__pycache__"))
    scripts=".trellis/scripts/"
    run(sys.executable,scripts+"init_developer.py","sample-win")
    run(sys.executable,scripts+"init_developer.py","another-device")
    assert run(sys.executable,scripts+"get_developer.py")=="sample-win"
    for path in [".trellis/.developer",".trellis/workspace/sample-win/journal-1.md",
                 "model.json","records.db","profile.json",".env","resume/test.docx"]:
        assert run("git","check-ignore",path)==path
    assert "session_auto_commit: false" in (repo/".trellis/config.yaml").read_text(encoding="utf8")
    hooks=json.loads((repo/".codex/hooks.json").read_text(encoding="utf8"))["hooks"]
    for event in ("UserPromptSubmit","SubagentStart"):
        command=hooks[event][0]["hooks"][0]["command"].split()
        assert command[:3]==["python","-X","utf8"] and len(command)==4
        assert (repo/command[-1]).is_file()
        if event=="UserPromptSubmit":
            state=run(sys.executable,*command[1:],stdin=json.dumps({"session_id":"sample","prompt":"test"}))
            context=json.loads(state)["hookSpecificOutput"]["additionalContext"]
            assert "workflow-state" in context and "preflight.py --sync" in context
            workflow=(repo/".trellis/workflow.md").read_text(encoding="utf8")
            for phase in ("planning","planning-inline","in_progress","in_progress-inline","no_task"):
                block=workflow.split(f"\n[workflow-state:{phase}]\n")[1].split(f"[/workflow-state:{phase}]")[0]
                assert "preflight.py --sync" in block and "单独审核" in block
                assert "docs/reviews.md" in block and "未解决讨论" in block and "--overlap" in block
subprocess.run([sys.executable, "-X", "utf8", str(ROOT/"tests/review_inbox_test.py")], check=True)
print("Team setup PASS")
