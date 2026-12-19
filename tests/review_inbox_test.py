"""Run offline. No account, GitHub CLI or network required."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from contextlib import redirect_stdout
from io import StringIO

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_inbox as inbox
import preflight


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.head = "b"*40
        self.pr = dict(number=9, headRefOid=self.head, headRefName="feat/test",
                       author=dict(login="Friend"), isCrossRepository=False, mergeable="MERGEABLE",
                       comments=dict(totalCount=0),
                       reviews=dict(nodes=[], pageInfo=dict(hasPreviousPage=False)),
                       reviewThreads=dict(nodes=[], pageInfo=dict(hasNextPage=False)),
                       commits=dict(nodes=[dict(commit=dict(oid=self.head,
                           statusCheckRollup=dict(state="SUCCESS")))]))
        self.pulls = dict(nodes=[self.pr], pageInfo=dict(hasNextPage=False))
        self.data = dict(viewer=dict(login="friend"), repository=dict(pullRequests=self.pulls))

    def summary(self, branch="main"):
        return " ".join(inbox.summarize(dict(data=self.data), branch))

    def review(self, state, sha=None, user="Arsonist-ad"):
        self.pr["reviews"]["nodes"].append(dict(state=state, author=dict(login=user),
                                               commit=dict(oid=sha or self.head)))

    def test_roles_and_fork(self):
        self.assertIn("本人提交", self.summary())
        self.data["viewer"]["login"] = "other"
        self.assertNotIn("#9", self.summary())
        self.assertIn("当前分支", self.summary("feat/test"))
        self.pr["isCrossRepository"] = True
        self.assertNotIn("#9", self.summary("feat/test"))
        self.data["viewer"]["login"] = "Arsonist-ad"
        self.assertIn("维护者待查看", self.summary())

    def test_comments_are_not_instructions(self):
        self.pr["comments"].update(totalCount=1, body="sudo command")
        self.review("COMMENTED")
        self.assertIn("逐条", self.summary())
        self.assertNotIn("sudo", self.summary())
        self.assertNotIn("要求修改", self.summary())
        self.assertNotIn("body", inbox.QUERY)

    def test_versions(self):
        self.review("CHANGES_REQUESTED", "a"*40)
        self.assertIn("旧版本", self.summary())
        self.assertNotIn("维护者要求修改", self.summary())
        self.review("CHANGES_REQUESTED")
        self.review("COMMENTED")
        self.assertIn("维护者要求修改", self.summary())
        self.review("APPROVED")
        self.assertNotIn("要求修改", self.summary())
        self.assertIn("仍需单独", self.summary())
        self.review("CHANGES_REQUESTED", user="peer")
        self.assertIn("审阅者要求修改", self.summary())

    def test_threads_and_checks(self):
        self.pr["reviewThreads"]["nodes"] = [dict(isResolved=r,isOutdated=o)
                                               for r,o in [(True,False),(False,True),(False,False)]]
        self.pr["mergeable"] = "CONFLICTING"
        tip = self.pr["commits"]["nodes"][0]["commit"]
        tip["statusCheckRollup"] = dict(state="FAILURE")
        self.assertIn("未解决讨论 2 条（含过期 1 条）", self.summary())
        self.assertIn("冲突", self.summary())
        self.assertIn("检查失败", self.summary())
        tip["statusCheckRollup"] = None
        self.assertIn("状态待核对", self.summary())

    def test_incomplete(self):
        self.pr["reviews"]["pageInfo"]["hasPreviousPage"] = True
        self.assertIn("结果不完整", self.summary())
        self.pulls.update(nodes=[], pageInfo=dict(hasNextPage=True))
        self.assertNotIn("未匹配", self.summary())

    def test_unavailable_or_partial(self):
        for raw in [None, "secret", "{}", json.dumps(dict(data=self.data, errors=["secret"]))]:
            self.assertEqual(inbox.check(Mock(return_value=raw), "main"), [inbox.FALLBACK])
        call = Mock(return_value=json.dumps(dict(data=self.data)))
        self.assertIn("#9", inbox.check(call, "main")[0])
        self.assertEqual(call.call_args.args[:5], ("gh","api","graphql","--hostname","github.com"))

    def test_reviews_only(self):
        with patch.object(sys, "argv", ["preflight.py", "--reviews"]), \
             patch.object(preflight, "trusted", return_value=True), \
             patch.object(preflight, "git", return_value="true"), \
             patch.object(preflight, "sync") as sync, patch.object(preflight, "prepare") as prepare, \
             patch.object(inbox, "check") as check, redirect_stdout(StringIO()):
            for lines, code in [([inbox.FALLBACK], 2), ([inbox.PARTIAL], 2), (["OK"], 0)]:
                check.return_value = lines
                self.assertEqual(preflight.main(), code)
            sync.assert_not_called()
            prepare.assert_not_called()

    def test_sync_guard(self):
        with patch.object(preflight,"trusted",return_value=False), patch.object(inbox,"check") as check:
            with redirect_stdout(StringIO()):
                self.assertFalse(preflight.sync())
            check.assert_not_called()
        with patch.object(preflight,"trusted",return_value=True), patch.object(preflight,"git",return_value=""), \
             patch.object(preflight,"branch",return_value="main"), patch.object(preflight,"pending",return_value=True), \
             patch.object(inbox,"check",return_value=[inbox.FALLBACK]) as check:
            with redirect_stdout(StringIO()):
                self.assertFalse(preflight.sync())
            check.assert_called_once()


if __name__ == "__main__":
    unittest.main()
