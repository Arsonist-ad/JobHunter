# 岗位库手动录入与本地管理
Arsonist-ad-win · feat/local-jobs · main b38ef0b · 路线图第二阶段，未合并。

## 验收
- 仅岗位名必填。三份虚构岗位可编辑、搜索、筛类型、收藏和确认删除，原文和个人补充分开。查重不覆盖。
- 不调用模型，不访问来源。旧库可用，岗位跟随资料库迁移。冲突和写入失败保留输入。
- Windows 隔离测试、构建与双尺寸预览，Ubuntu 待验证。

## 边界
新增 Jobs.jsx、jobs.css、jobs.py 和独立回归测试。src.jsx 仅导航，start.py 仅初始化和路由，避开 #6 问卷。沿用本地 SQLite、X-Library 与版本检查。暂缓模型解析、匹配和投递。
