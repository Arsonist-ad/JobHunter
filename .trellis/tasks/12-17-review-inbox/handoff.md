# 审核反馈交接

负责人 Arsonist-ad-win。feat/review-inbox，基于 main 50d0edf。开工时汇总本人、同分支或维护者关注的 PR。仅查反馈使用 scripts/preflight.py --reviews。必须由助手核实评论全文和作者，区分旧版本和未解决讨论，不自动公开回复。

Windows 已验证 8 项反馈模拟、9 项开工模拟、团队检查、npm run build 与隔离 Playwright 冒烟。独立环境首次安装测试依赖失败，通过官方软件源安装后复测成功。本机缺少 gh，验证了不可用提示与 GitHub 插件只读查询。真实 gh 查询、其他设备及 Ubuntu 待验。未修改存储、业务或账号权限。

下一步请在有反馈的 PR 上用本人已授权账号核对结果。回退时移除脚本、测试和文档入口，无用户数据迁移。
