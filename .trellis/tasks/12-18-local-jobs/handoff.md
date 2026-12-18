# 岗位库交接

Arsonist-ad-win · Windows · feat/local-jobs · 基于 b38ef0b。本机开发，尚未发布。归档分支遗留的 12-15、12-17 任务移动不属于本次工作，发布时逐项区分。

- 入口在岗位库。Jobs.jsx 负责列表和核对，jobs.py 管理岗位，storage.py 校验迁移。表单仅需岗位名。手动补充和原文分开，尚无 AI 解析。
- 用 tests/jobs_smoke.py 复现三份虚构岗位、重名另存、失败与冲突保留输入、旧库升级及迁移。Windows 构建、原冒烟和岗位测试通过。预览在 .trellis/.runtime/jobs-preview，仅本机。Ubuntu 与实体手机待验。
- PR #6 仍在复审，公共文件 src.jsx 和 start.py 仅接入口，发布前重新查重并回归问卷。未改问卷分支。
- 下一步先体验录入与查找，再确定 AI 提取的原文定位、条件冲突与缺失字段规则。合并验收后再更新路线图。
