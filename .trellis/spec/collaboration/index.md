# 协作与任务

## 开工

先按 [开工助手](../../../docs/start-here.md) 核对版本，再选分支、准备环境。不要误把上次会话的任务当成新需求，尤其当分支提交已经进入主线时。每个 PR 的最新提交都需维护者单独审核和授权合并。

按 [贡献指南](../../../CONTRIBUTING.md) 同步，检查远端分支和打开的 PR。任务在各自分支里，单看本地列表可能看不到别人刚认领的任务。为同一模块指定一位负责人，独立改动分支分开，避免多人同时修改同一任务的状态。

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
