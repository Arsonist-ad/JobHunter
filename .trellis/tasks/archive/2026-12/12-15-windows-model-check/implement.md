# 执行计划（已批准）

1. 从同步后的 main 创建 feat/windows-model-check，先核对并发修改。使用 tests/smoke.py:18–34 的连接替身和本地模拟服务，先覆盖各阶段、重试次数与消息脱敏。
2. 在 model.py 实现分类和两个检查模式，再在 start.py 接入请求校验。断言密钥不会转发给新地址、测试不会写入配置或携带个人字段。
3. 接入 src.jsx 和 style.css，验证取消、重复点击、切换服务、键盘、360px 和 1280px 布局。回归无模型、Codex 和真实业务的模拟流程。
4. 分别运行 npm run build 和独立环境的 python tests/smoke.py。记录 Windows、Ubuntu 各自的实际结果及未测项。停用测试入口时同时移除对应路由，保留原有保存流程。
