# 目录与职责

`index.html` 加载 `src.jsx`，`style.css` 维护布局。新功能沿用 React 和 Vite。页面组件负责呈现和操作，计算放独立模块。例如 `related(rows, record)` 在 `experience.js` 完成本地推荐，`LinkRecord` 呈现候选并等待选择。

`interview.js` 保留离线流程。新功能先查已有函数，抽取重复逻辑时同步更新导入与测试。构建产物放在 dist，禁止直接修改产物。新增运行时依赖要解释取舍，提交锁文件。
