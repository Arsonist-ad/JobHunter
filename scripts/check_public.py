"""Check the Git index (never read the user's live configuration)."""
import argparse
import re
import subprocess
from pathlib import PurePosixPath

PRIVATE = re.compile(
    r"(^|/)(?:\.env[^/]*|\.developer|\.current-task|(?:model|profile|auth|credentials|config)\.json|"
    r"secrets\..*|.*\.(?:db.*|sqlite.*|local\.json|key|pem|docx?|pdf|odt|xlsx)|A-经历-.*\.json)$"
    r"|(^|/)(?:\.a-career|private|exports|resumes?|\.runtime|\.codex/sessions|\.trellis/workspace/[^/]+)/"
    r"|(?:简历|个人资料|个人档案)", re.I)
PATTERNS = {
    "credential": re.compile(r"sk-[\w-]{16,}|gh[pousr]_\w{16,}|github_pat_\w{16,}|-----BEGIN [A-Z ]*PRIVATE KEY|Bearer\s+[\w.-]{16,}"),
    "key literal": re.compile(r"""(?i)["']?(?:api_?key|password|secret|key)["']?\s*[:=]\s*["'][a-z0-9_+./=-]{16,}["']"""),
    "home path": re.compile(r"(?i)(?:/(?:home|Users)/|[a-z]:\\Users\\)[^/\s\\|]+[/\\]"),
    "contact": re.compile(r"(?<!\d)1[3-9][0-9]{9}(?!\d)|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"),
}


def issues(name, blob):
    if PRIVATE.search(name):
        yield "private filename"
    if b"\x00" in blob:
        return
    for line_no,line in enumerate(blob.decode("utf8",errors="replace").splitlines(),1):
        if name==".trellis/.template-hashes.json":
            line=re.sub(r'(:\s*)"[a-f0-9]{64}"',r'\1"HASH"',line)
        for label,pattern in PATTERNS.items():
            if pattern.search(line):
                yield f"{line_no} {label}"


def git(*args):
    return subprocess.check_output(["git",*args])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged",action="store_true",help="only new or changed index entries")
    args=parser.parse_args()
    changed=set(git("diff","--cached","--name-only","--diff-filter=ACMRT","-z").split(b"\0")) if args.staged else None
    count=errors=0
    for entry in git("ls-files","--stage","-z").split(b"\0"):
        if not entry:
            continue
        info,path=entry.split(b"\t",1)
        if changed is not None and path not in changed:
            continue
        mode,oid,stage=info.split()
        if stage!=b"0" or mode==b"160000":
            raise SystemExit("Resolve conflicts or inspect submodules before publishing.")
        count+=1
        name=str(PurePosixPath(path.decode("utf8",errors="replace")))
        for problem in issues(name,git("cat-file","blob",oid.decode())):
            print(f"{name}: {problem}")
            errors+=1
    print(f"Checked {count} index entries, {errors} potential issues")
    return int(errors>0)


if __name__=="__main__":
    raise SystemExit(main())
