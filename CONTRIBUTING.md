# 一起开发 JobHunter

只想试用请看 [README](README.md)。参与开发请先读 [产品范围](docs/product.md)、[路线图](ROADMAP.md) 和 [隐私约定](docs/privacy.md)。

## 把下面一段交给新电脑上的 Codex

> 在当前电脑上接入 Arsonist-ad/JobHunter。先查有没有现成的仓库，有就核对 origin、分支和未提交改动，避免覆盖。没有就用 HTTPS 克隆 https://github.com/Arsonist-ad/JobHunter.git 。打开仓库根目录，读取 AGENTS.md 和 CONTRIBUTING.md。若当前分支没有这些文件，请先核实协作配置 PR 是否已合并。检查 Git、Node.js 22.12+、Python 3.10+，按本文创建本机 Trellis 身份，已有身份保留。用 npm ci 和 npm run build 验证项目，列出当前共享任务。检查 Hooks 命令并说明我需要在本机审核什么。不要改全局设置、操作私人资料、替我批准脚本、提交或推送。最后报告分支、构建结果和未完成项。

首次初始化只需要仓库内的 Python 脚本，无需重新生成 Trellis。每台机器选一个公开昵称，限字母、数字、下划线和短横线。下面以项目维护者的 Windows 电脑为例，其他人换自己的名字。Windows 若只有 `py -3`，可用它替换下面的 `python`，Ubuntu 可用 `python3`。

```sh
python .trellis/scripts/init_developer.py Arsonist-ad-win
python .trellis/scripts/get_developer.py
python .trellis/scripts/task.py list
npm ci
npm run build
```

Codex 请直接打开含 `AGENTS.md` 的仓库根目录。审阅 [.codex/hooks.json](.codex/hooks.json) 和其中的脚本。使用支持 Hooks 的 Codex CLI 时，检查本机 `python --version`，在 `/hooks` 里逐项查看并仅批准信任的命令。若不可用，直接读取 AGENTS.md、当前任务和相关规范也能协作。Hook 仅补充本地上下文，不拉取或上传代码。参考 [Trellis 平台说明](https://docs.trytrellis.app/advanced/multi-platform.md)。

## 开始任务

1. 先看远端分支、打开的 PR 和任务负责人。重叠时先商定谁改哪个文件。一个任务一个分支。已有工作要继续时切回原分支。
2. 以下示例只适用于干净工作区和新任务。若有本地改动、分支分叉、同名远程分支或未解决冲突，先保留现场并说明情况。不要为了同步而清理或覆盖他人的文件。

```sh
git status --short --branch
git fetch origin --prune
git branch -r
git switch main
git pull --ff-only origin main
git switch -c fix/windows-api
```

3. 使用 [任务与交接规则](.trellis/spec/collaboration/index.md) 记录目标、验收条件和接手人。向 Codex 说“按当前任务实现并测试，给我看差异，先别推送”即可。
4. 分支前缀用 `feat/`、`fix/`、`refactor/`、`test/`、`docs/` 或 `chore/`。提交示例为 `fix: 区分解析失败与连接超时`。

## 验证与提 PR

在独立 Python 环境中安装测试依赖，CI 使用 Python 3.12。测试使用临时数据库、模拟模型和 Chromium，不需要 API Key。Linux 缺少浏览器系统库时按 Playwright 提示安装。

```sh
npm ci
npm run build
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/smoke.py
```

如果 Linux 上本机服务返回 200，Chromium 却报 `ERR_INSUFFICIENT_RESOURCES`，先检查内存、交换区和临时目录。若 /tmp 是内存盘，可为本次测试临时指定本机磁盘上的可写目录作为 TMPDIR，然后重跑同一套用例。不要把测试数据放进待提交目录。

逐个暂存本任务的文件。查看 `git diff --cached --stat` 和 `git diff --cached`，本地核对提交邮箱是否愿意公开。运行下面的检查，发现问题先撤出对应文件并处理。脚本只报文件和行号，不能代替人工审查。

```sh
git diff --cached --check
python scripts/check_public.py --staged
```

经授权提交后再执行 `git push -u origin HEAD`。在 GitHub 选本分支向 main 发 PR，填写模板，请另一人审查。优先核对数据丢失、隐私、模型费用、兼容性和回归测试。两端 CI 通过且审查意见已处理后由维护者合并。仓库规则是否强制执行取决于 GitHub 设置。禁止强推 main。

## 换电脑

在原设备写好 [交接单](docs/handoff.md)，把它与工作代码一起提交、推送到任务分支。第二台电脑先确认工作区干净，执行 `git fetch origin`，首次用 `git switch --track origin/fix/windows-api`，已有本地分支用 `git switch fix/windows-api` 和 `git pull --ff-only`。把示例分支名换成实际任务分支。比较两台设备的 `git rev-parse HEAD`，再读取任务目录的 `handoff.md`。本机日志与聊天不会跟随分支同步。
