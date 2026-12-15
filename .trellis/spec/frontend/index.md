# 前端规范

开发前确认本次改动涉及无模型、API、Codex 中的哪些路径，以及是否改动后端字段。优先延续 Material 3 风格和现有组件。不要把真实经历放进演示或测试。

| 改动 | 先看 |
| --- | --- |
| 模块拆分与依赖 | [目录与职责](directory-structure.md) |
| 表单、列表、弹窗 | [组件](component-guidelines.md) · [设计](../design/index.md) |
| 请求和计时器 | [React Hooks](hook-guidelines.md) |
| 跨页和草稿数据 | [状态](state-management.md) |
| 后端或 AI 交互 | [字段契约](type-safety.md) · [AI](../ai/index.md) |
| 交付 | [验收清单](quality-guidelines.md) |

交付前构建，跑隔离测试，手动核对受影响的视口和键盘流程。
