# 投递管理

在服务端校验资料库和修订号、岗位与版本关系。接入列表与编辑弹窗，复用静态简历预览。测试虚构记录，回归旧功能。

Arsonist-ad-win 在 Applications.jsx、applications.py、Practice.jsx、applications.css、src.jsx 和 tests/applications_smoke.py 内完成，回归原投递流程。

可选 AI 选题和单段复盘通过 practice.py、model.py、start.py、Practice.jsx 完成，遵循 .trellis/spec/ai/index.md。

Arsonist-ad-win 在 practice.py、applications.py、storage.py、Practice.jsx、Applications.jsx、applications.css 与 tests/applications_smoke.py 实现快照和删除。

tests/journey.py 使用浏览器从零录入经历，匹配、导出 PDF、关联投递、恢复复盘，再核对保存新经历。桌面与 360 宽度均加入 verify.yml。
