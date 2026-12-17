# Windows 端交接 · 2026-12-15

负责人 Arsonist-ad-win。目标 main，基线 b43063b。独立分支 feat/storage-location，等待 PR 审查。

临时 SQLite 库迁移、重启、历史校验、原库保留、配置隔离、断盘恢复、同名 JSON 导出、旧页面拒写、权限及磁盘错误回滚通过。

- Windows Python 3.13.14 下 npm run build 和虚拟环境 python -X utf8 tests/smoke.py 通过。构建有 lucide-react 指令警告。
- WSL Ubuntu 26.04、Python 3.14.4 使用同一前端构建产物，运行 python3 tests/smoke.py 通过。Playwright 1.60.0 使用 Ubuntu 24.04 的 Chromium 无头包和临时运行库。未单独在 Linux 构建。
- 使用本地模拟服务和目录选择替身。未调用真实付费接口，未手动验收系统文件夹选择器、物理磁盘拔插和中文输入法。
- 接手前核对远端分支提交号，阅读本任务的需求和设计。未经授权不要合并。
