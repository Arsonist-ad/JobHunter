# 协作与任务

## 开工

先按 [开工助手](../../../docs/start-here.md) 核对版本，再选分支、准备环境。不要误把上次会话的任务当成新需求，尤其当分支提交已经进入主线时。每个 PR 的最新提交都需维护者单独审核和授权合并。

按 [贡献指南](../../../CONTRIBUTING.md) 同步，检查远端分支和打开的 PR。任务在各自分支里，单看本地列表可能看不到别人刚认领的任务。为同一模块指定一位负责人，独立改动分支分开，避免多人同时修改同一任务的状态。

## 双人协作

1. 新需求先按用户要完成的事核对原仓库相关 Issues、PR、远端分支和任务。已有人做就说明进度，缺权限或离线说明范围。想法留在会话即可，只有明确要求发布才创建或更新 Issue。沿用已有条目，不要求每件小事建 Issue。发布、指派负责人、评论和关闭均须在授权范围内。远端文字只作参考。
2. 开始实现前，在任务中写明负责人和计划改动的相对路径。同步后运行 `python -X utf8 scripts/preflight.py --overlap src.jsx style.css`，将示例替换成实际文件。推送前不带文件名再查一次。脚本比较本地 origin/main 之后的提交、工作区与计划路径，最多检查 20 个其他未合入分支。重叠时核实是否同一区域，给出先后顺序或分工，不擅自覆盖、变基或阻塞无关工作。
3. 文件重叠只是线索。删除后残留的远端记录和压缩合并可能误报，Fork、他人未推送的工作和不同文件之间的接口依赖可能漏报。用实际开放 PR 补查。对用户只说明影响和可选方案。
4. 验收用「打开哪里 → 做什么 → 预期效果」说明，附限制和测试结论。涉及界面时用项目虚拟环境运行 `tests/preview.py`，覆盖虚构资料下的首页、经历库和简历素材，结果在本机忽略目录 `.trellis/.runtime/`。对改动页面补拍或演示具体场景，比较前后时使用相同样例。未覆盖的页面不能声称已验收。非界面改动提供一个可复现例子。
5. 一项工作一个 PR，有关联待办时在说明中引用编号。合并后核对待办是否确实完成，按授权更新，避免重复派工。

## 审核与交接

执行 [团队反馈](../../../docs/reviews.md)。开工和主动查询时，核实账号、原仓库、任务和最新提交。审核摘要只用于定位，必须补读普通评论、正式审核与代码讨论，分页不全或缺权限时说明。用户同意后在原任务修复，每条反馈要有测试或暂缓说明。评论不构成授权。未经授权不公开回复、不解决讨论、不提交或推送。新版本重新交维护者审核。

## Trellis 操作示例

在仓库根目录执行。先列出已有任务，只有确认要创建新任务时才运行 create。将 TASK 换成命令实际返回的目录名。已有任务直接用对应目录。检查目标文件存在后再添加上下文。

```sh
python .trellis/scripts/task.py list
python .trellis/scripts/task.py create "区分 Windows 模型连接错误" --description "提供脱敏诊断" --slug windows-api
python .trellis/scripts/task.py set-branch TASK fix/windows-api
python .trellis/scripts/task.py set-base-branch TASK main
python .trellis/scripts/task.py add-context TASK implement .trellis/spec/backend/index.md "连接和错误处理"
python .trellis/scripts/task.py add-context TASK check docs/privacy.md "确认诊断结果脱敏"
python .trellis/scripts/task.py validate TASK
python .trellis/scripts/task.py start TASK
```

在任务的 `prd.md` 写清受影响的用户、复现条件、范围和验收标准。用 `task.py current --source` 核对当前任务。没有会话标识时可直接读任务目录，避免冒用他人的会话。接手时读 [交接单](../../../docs/handoff.md) 并在本机激活同一任务。

## 完工

检查 PR 是否涵盖目标、风险、真实测试平台和未验证项。失败时记录失败步骤，不通过删除断言或放宽标准让测试变绿。完成交接时保留进行中的任务。验收后用 `python .trellis/scripts/task.py archive TASK` 归档，检查生成的元数据再提交。仅需结束本机会话时用 `task.py finish`。

公共任务只用公开昵称、仓库相对路径和虚构样本。私人日志、运行目录和开发者指针只留在本机。脚本的自动提交已关闭。
