"""Read-only JobHunter review summary. Never request comment bodies or store credentials."""
import json
import re

# One bounded query. The agent must follow up on pagination and read actual discussions.
QUERY = """
query {
  viewer { login }
  repository(owner:"Arsonist-ad", name:"JobHunter") {
    pullRequests(first:25, states:[OPEN], orderBy:{field:UPDATED_AT,direction:DESC}) {
      pageInfo { hasNextPage }
      nodes {
        number headRefOid headRefName isCrossRepository mergeable
        author { login }
        comments { totalCount }
        reviews(last:30) {
          pageInfo { hasPreviousPage }
          nodes { author { login } state commit { oid } }
        }
        reviewThreads(first:50) {
          pageInfo { hasNextPage }
          nodes { isResolved isOutdated }
        }
        commits(last:1) { nodes { commit { oid statusCheckRollup { state } } } }
      }
    }
  }
}
"""
OWNER = "arsonist-ad"
CHECKS = {"FAILURE": "检查失败", "ERROR": "检查异常", "PENDING": "正在检查",
          "EXPECTED": "等待检查", "SUCCESS": "汇总检查通过"}
PARTIAL = "结果不完整，请助手翻页核对全部反馈。"
FALLBACK = "审核反馈未核实。请助手用 GitHub 插件核对本人和当前任务的 PR，检查普通评论、审核及未解决讨论。"


def summarize(payload, branch):
    if payload.get("errors"):
        raise ValueError
    data = payload["data"]
    viewer = data["viewer"]["login"].casefold()
    if not viewer:
        raise ValueError
    pulls = data["repository"]["pullRequests"]
    incomplete = pulls["pageInfo"]["hasNextPage"]
    lines = []
    for pr in pulls["nodes"]:
        author = (pr["author"] or {}).get("login", "").casefold()
        own = viewer == author
        current = not pr["isCrossRepository"] and branch == pr["headRefName"]
        if not (own or current or viewer == OWNER):
            continue
        number, sha = pr["number"], pr["headRefOid"]
        if type(number) is not int or not re.fullmatch("[a-f0-9]{40}", sha):
            raise ValueError
        role = "本人提交" if own else "当前分支" if current else "维护者待查看"
        parts = [f"PR #{number}（{role}，{sha[:7]}）"]
        if pr["mergeable"] == "CONFLICTING":
            parts.append("存在合并冲突")
        tip = pr["commits"]["nodes"][0]["commit"]
        if tip["oid"] != sha:
            raise ValueError
        state = (tip["statusCheckRollup"] or {}).get("state")
        parts.append(CHECKS.get(state, "检查状态待核对"))
        reviews, threads = pr["reviews"], pr["reviewThreads"]
        incomplete |= reviews["pageInfo"]["hasPreviousPage"] or threads["pageInfo"]["hasNextPage"]
        opinions = {}
        for review in reviews["nodes"]:
            login = (review["author"] or {}).get("login", "").casefold()
            if login and review["state"] in ("CHANGES_REQUESTED", "APPROVED"):
                opinions[login] = review
        for login, review in opinions.items():
            if (review["commit"] or {}).get("oid") != sha:
                parts.append("旧版本审核需复核")
            elif review["state"] == "CHANGES_REQUESTED":
                parts.append("维护者要求修改" if login == OWNER else "有审阅者要求修改")
            elif login == OWNER:
                parts.append("维护者已审阅通过，仍需单独合并授权")
        unresolved = [t for t in threads["nodes"] if not t["isResolved"]]
        if unresolved:
            old = sum(t["isOutdated"] for t in unresolved)
            parts.append(f"未解决讨论 {len(unresolved)} 条（含过期 {old} 条）")
        if pr["comments"]["totalCount"] or reviews["nodes"]:
            parts.append("有评论或审核记录，请逐条核对内容和后续回复")
        lines.append(" · ".join(dict.fromkeys(parts)))
    if incomplete:
        lines.append(PARTIAL)
    return lines or ["未匹配到本人或当前分支的开放 PR，请结合任务交接核对代提交。"]


def check(execute, branch):
    try:
        raw = execute("gh", "api", "graphql", "--hostname", "github.com",
                      "-f", "query=" + QUERY, timeout=15, optional=True)
        if not raw:
            return [FALLBACK]
        return summarize(json.loads(raw), branch)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return [FALLBACK]
