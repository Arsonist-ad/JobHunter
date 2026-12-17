# 双人协作交接

负责人 Arsonist-ad-win。feat/pair-workflow，基于 main e558f91。范围为 scripts/preflight.py、tests 下的协作与预览验证、GitHub 模板及 CI、接入文档和 Trellis 提醒。与问卷功能文件无重叠。

Windows 本机通过 8 项审核模拟、10 项开工测试、团队检查、构建、虚构数据冒烟及 360px / 1280px 各三张预览。首次预览缺少虚构资料库状态，补齐后验证通过。CI 仅执行检查，截图不上传。

复现用 scripts/preflight.py --overlap src.jsx model.py 查看未合入的同文件修改。仅为协调提示，不保证能发现他人本机工作。需对照 Issues 和 PR。界面改动另外演示具体路径。双平台以对应 PR 的最新结果为准，回退本次改动无需迁移数据。
