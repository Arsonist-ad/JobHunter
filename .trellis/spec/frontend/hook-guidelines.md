# React Hooks

请求控制器用 `useRef` 保持引用。`ask` 只允许当前请求更新结果，取消后异步返回不能覆盖新草稿。不要在渲染期间发请求或自动重发已提交的模型调用。

`Progress` 在 `useEffect` 中启动计时器和 online/offline 监听，卸载时清除两者。增加订阅或定时器时成对清理，核对依赖变化后是否读到了过期状态。React Hooks 与开发工具的 Codex Hooks 用途不同。
