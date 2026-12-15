# 开工助手交接

负责人 Arsonist-ad-win，分支 feat/auto-preflight。使用 docs/start-here.md 接入。无业务数据变更。

Windows 本地通过 tests/team.py、tests/preflight.py（9 项，使用临时远端和两份工作副本）、npm run build、虚拟环境 tests/smoke.py。另用临时副本两次实际准备，验证复用。Hook 验证涵盖脚本和提醒模板，每台设备仍需本人审核。

合并前核对 GitHub Windows 和 Ubuntu 两项结果。后续 PR 均需维护者逐一审核最新版本。未设置服务器端强制规则。
