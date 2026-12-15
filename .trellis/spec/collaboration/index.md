# 协作与任务

## 开工

按 [贡献指南](../../../CONTRIBUTING.md) 同步，检查远端分支和打开的 PR。任务在各自分支里，单看本地列表可能看不到别人刚认领的任务。为同一模块指定一位负责人，独立改动分支分开，避免多人同时修改同一任务的状态。

## Trellis 操作示例

在仓库根目录执行。先列出已有任务，只有确认要创建新任务时才运行 create。将 TASK 换成命令实际返回的目录名。已有任务直接用对应目录。检查目标文件存在后再添加上下文。

```sh
python .trellis/scripts/task.py list
python .trellis/scripts/task.py create "区分 Windows 模型连接错误" --slug windows-api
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
