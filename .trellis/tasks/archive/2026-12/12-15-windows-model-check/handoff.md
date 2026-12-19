# Windows 端交接 · 2026-12-15

负责人 Arsonist-ad-win。目标 main，基线 b43063b。独立分支 feat/windows-model-check，等待 PR 审查。

模拟网络、TLS、认证、响应超时和错误格式。网络检查不发 HTTP，试调用需单独确认，原有模型与无模型流程通过。

- Windows Python 3.13.14 下 npm run build 和虚拟环境 python -X utf8 tests/smoke.py 通过。构建有 lucide-react 指令警告。
- WSL Ubuntu 26.04、Python 3.14.4 使用同一前端构建产物，运行 python3 tests/smoke.py 通过。Playwright 1.60.0 使用 Ubuntu 24.04 的 Chromium 无头包和临时运行库。未单独在 Linux 构建。
- 使用本地模拟服务。未调用真实付费接口，未手动验收中文输入法。
- 接手前核对远端分支提交号，阅读本任务的需求和设计。未经授权不要合并。
