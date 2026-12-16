# 设计

- 在 start.py 的 /ai 上新增可选 survey=true。model.py 为首轮提供专用中文提示词和 Codex 严格 schema。questions 非空时不采用中间草稿。空题时要求有效草稿。旧请求保留原契约，finish=true 按事实出稿。
- 按顺序校验唯一 ID、类型、文字长度、选项、条件引用。条件只能引用在先选择题的一个选项。输入和模型返回均按不可信文本处理。错误沿用可恢复提示。
- src.jsx 持有临时问卷和原始问答，问卷组件按可见条件派生回答，复用 Controls、Progress、核对弹窗，响应式样式沿用 style.css 和 trail.svg。隐藏分支清空，生成时只发送已答题干和答案。无模型时沿用 interview.js。
- 仅在确认保存时写库，不持久化选项和问卷。tests/smoke.py 覆盖双提供方和跨层契约。同步 AI 规范与使用说明。
