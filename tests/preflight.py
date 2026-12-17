"""Run offline with a disposable remote. Never operate on the developer's checkout."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import preflight as pf


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.repo = self.home / "朋友 workspace"
        self.remote = self.home / "upstream.git"
        self.author = self.home / "author"
        self.remote.mkdir()
        self.git(self.remote, "init", "--bare", "-b", "main")
        self.git(self.home, "clone", str(self.remote), str(self.author))
        self.commit(self.author, "one")
        self.git(self.author, "push", "origin", "main")
        self.git(self.home, "clone", str(self.remote), str(self.repo))
        self.patches = [patch.object(pf.review_inbox, "check", return_value=[]),
                        patch.object(pf, "ROOT", self.repo),
                        patch.object(pf, "TRUSTED", {str(self.remote)})]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def git(folder, *args):
        return subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture",
                               "-c", "commit.gpgSign=false", *args], cwd=folder, check=True,
                              capture_output=True, timeout=20).stdout.strip()

    def commit(self, repo, label):
        (repo/"index.html").write_text(label, encoding="utf8")
        self.git(repo, "add", "index.html")
        self.git(repo, "commit", "-m", label)

    def update(self):
        self.commit(self.author, "two")
        self.git(self.author, "push", "origin", "main")

    def check_sync(self, expected):
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            result = pf.sync()
        self.assertEqual(result, expected, log.getvalue())
        self.assertNotIn(str(self.home), log.getvalue())
        return log.getvalue()

    def test_overlap(self):
        self.git(self.author, "switch", "-c", "feat/peer")
        self.commit(self.author, "peer")
        (self.author/"extra.js").write_text("sample")
        self.git(self.author, "add", "extra.js")
        self.git(self.author, "commit", "-m", "add file")
        self.git(self.author, "push", "origin", "feat/peer")
        self.git(self.repo, "fetch", "origin")

        def report(*paths):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                pf.overlap(paths)
            return out.getvalue()

        self.assertIn("未发现同改", report())
        self.assertIn("index.html", report("./index.html"))
        (self.repo/"extra.js").write_text("different")
        self.assertIn("extra.js", report())
        (self.repo/"extra.js").unlink()
        (self.repo/"index.html").write_text("local")
        self.assertIn("index.html", report())
        self.git(self.repo, "add", "index.html")
        self.assertIn("index.html", report())
        self.git(self.repo, "switch", "-c", "feat/peer")
        self.assertEqual("", report("index.html"))
        self.git(self.repo, "switch", "-c", "feat/mine")
        self.commit(self.repo, "mine")
        self.assertIn("feat/peer", report())
        self.git(self.author, "push", "origin", "HEAD:main")
        self.git(self.repo, "fetch", "origin")
        self.assertEqual("", report("index.html"))

    def test_fast_forward(self):
        self.update()
        self.assertIn("已更新", self.check_sync(True))
        self.assertEqual((self.repo/"index.html").read_text(), "two")
        self.assertIn("一致", self.check_sync(True))

    def test_protect_local(self):
        self.update()
        (self.repo/"notes").write_text("untouched")
        self.check_sync(False)
        self.assertEqual((self.repo/"notes").read_text(), "untouched")
        self.assertEqual((self.repo/"index.html").read_text(), "one")
        self.git(self.repo, "add", "notes")
        self.check_sync(False)
        self.commit(self.repo, "mine")
        self.assertIn("分叉", self.check_sync(False))
        self.assertEqual((self.repo/"index.html").read_text(), "mine")

    def test_wrong_remote_and_offline(self):
        with patch.object(pf, "TRUSTED", set()):
            self.assertIn("来源", self.check_sync(False))
        self.remote.rename(self.home/"offline")
        self.assertIn("离线", self.check_sync(False))

    def test_never_switch_or_merge_main_into_feature(self):
        self.git(self.repo, "switch", "-c", "feat/sample")
        self.update()
        self.check_sync(False)
        self.assertEqual(self.git(self.repo, "branch", "--show-current"), b"feat/sample")
        self.assertEqual((self.repo/"index.html").read_text(), "one")
        self.git(self.repo, "switch", "--detach")
        self.check_sync(False)

    def test_cache_and_failure(self):
        for name in ("package.json", "package-lock.json", "trail.svg"):
            (self.repo/name).write_text("{}")
        cache = {}
        calls = []
        def fake(*args, **kwargs):
            calls.append(args[1])
            if args[1]=="ci":
                (self.repo/"node_modules").mkdir(exist_ok=True)
            else:
                (self.repo/"dist").mkdir(exist_ok=True)
                (self.repo/"dist/index.html").write_text("built")
        with patch.object(pf, "execute", fake), patch.object(pf, "node_ready", return_value=True):
            pf.frontend(cache, "v1", True)
            pf.frontend(cache, "v1", True)
            self.assertEqual(calls, ["ci", "run"])
            (self.repo/"index.html").write_text("updated")
            pf.frontend(cache, "v1", True)
            self.assertEqual(calls[-2:], ["run", "run"])
            (self.repo/"package-lock.json").write_text('{"packages":{}}')
            pf.frontend(cache, "v1", True)
            self.assertEqual(calls[-2:], ["ci", "run"])
            with patch.object(pf, "execute", side_effect=pf.Blocked("failure")):
                with self.assertRaises(pf.Blocked):
                    pf.frontend(cache, "v2", True)
            pf.frontend(cache, "v2", True)
            self.assertEqual(calls, ["ci","run","run","ci","run","ci","run"])
            (self.repo/"dist/index.html").unlink()
            pf.frontend(cache, "v2", True)
            self.assertEqual(calls[-1], "run")
            with patch.object(pf,"node_ready",side_effect=[False,True]):
                pf.frontend(cache, "v2", True)
                self.assertEqual(calls[-2:], ["ci","run"])

    def test_python_tools(self):
        requirements=self.repo/"tests/requirements.txt"
        requirements.parent.mkdir()
        requirements.write_text("playwright==1.60.0")
        python=self.repo/pf.VENV
        python.parent.mkdir(parents=True)
        python.touch()
        calls=[]
        def simulate(*args, **kwargs):
            if args[1]=="-m":
                calls.append(args[2:4])
            return "1.60.0"
        with patch.object(pf,"execute",simulate):
            cache={}
            pf.test_environment(cache,True)
            pf.test_environment(cache,True)
            self.assertEqual(calls.count(("pip","install")),1)
            requirements.write_text("playwright==1.61.0")
            pf.test_environment(cache,True)
            self.assertEqual(calls.count(("pip","install")),2)
            self.assertNotIn(("playwright","install"),calls)

    def test_deleted_tracking_branch(self):
        self.git(self.repo,"switch","-c","feat/old")
        self.git(self.repo,"push","-u","origin","feat/old")
        self.git(self.author,"push","origin","--delete","feat/old")
        self.check_sync(False)
        self.assertEqual(self.git(self.repo,"branch","--show-current"),b"feat/old")

    def test_local_commits_and_wrong_upstream(self):
        self.commit(self.repo,"local")
        self.assertIn("未推送",self.check_sync(False))
        self.git(self.repo,"switch","-c","feat/local","--track","origin/main")
        self.check_sync(False)
        self.assertEqual(self.git(self.repo,"branch","--show-current"),b"feat/local")

    def test_merged_task_hint(self):
        task = self.repo/".trellis/tasks/01-01-example"
        task.mkdir(parents=True)
        (task/"task.json").write_text(json.dumps({"branch":"feat/example","status":"in_progress"}))
        self.git(self.repo, "branch", "feat/example")
        self.git(self.repo, "update-ref", "refs/remotes/origin/feat/example", "HEAD")
        log=io.StringIO()
        with contextlib.redirect_stdout(log):
            pf.tasks()
        self.assertIn("待核对归档",log.getvalue())
        self.assertTrue((task/"task.json").exists())


if __name__ == "__main__":
    unittest.main()
