# AI 岗位解析交接

Arsonist-ad-win · feat/job-parser · 基于 main 5a385b0，手动岗位库 #11 已合并。本次送审仅含岗位解析及验收。旧归档移动单独保留。
- Jobs.jsx 和 JobParser.jsx 处理确认、勾选与复核。start.py 仅放行招聘原文，model.py 复用两种模型传输，job_parser.py 校验摘录，jobs.py 保存。与问卷 #6 共享部分入口，发布前重新核对冲突。
- Windows 使用虚构招聘信息验证，运行构建、tests/test_job_parser.py 和 tests/jobs_smoke.py。查看岗位库 → 新增岗位 → 粘贴原文 → AI 解析岗位。无模型保持手填。
- Windows 本机通过 Codex 适配器分别测试公开零售运营、英文商业分析实习、软件校招资格片段。单次共 34 条原文可定位，核对了到岗周期、毕业窗口和多选一。未验证真实第三方 API，Ubuntu 看本 PR 的 CI。结果不能代表所有招聘信息的准确率。保留模型失败时整批退出，不做自动简历匹配。
