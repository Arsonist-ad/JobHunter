# Python 后端

- 本地单用户服务入口为 `start.py`。继续使用回环地址，保留 Host、Origin、JSON 类型和请求大小校验。
- `init_db()` 处理 SQLite 初始化和升级。用临时目录测试全新与旧版数据库。更新经历时保留版本冲突检查和历史记录，删除时清理历史。
- `public_config()` 仅返回允许公开的字段。返回密钥状态用 `hasKey`。只有用户同意时才把基本资料传入模型。
- `model.py` 处理模型请求。区分建立连接失败和已发出请求后的中断，避免重复计费。仅返回脱敏阶段和错误，不输出密钥、原始响应或私人经历。
- 示例见 `tests/smoke.py` 的本地 Fixture 和 Codex 替身。保持文件操作跨平台，替换文件前关闭句柄。

## 本机存储位置

### 范围
修改资料读写和迁移时同时核对浏览器、Handler 和 storage.py。

### 接口
GET /storage 返回位置、available、version。POST /storage/select、/storage/apply、/storage/export 处理选择、确认和导出。

### 契约
页面初始读取 version，写入资料、配置、调用 /ai 和存储操作携带 X-Library。select 接受 kind（database、export 或 recover）和可选 reset。apply 仅接受本机选择得到的短期 token 和 confirmed=true。切换后更新 version。A_DATA_DIR 决定偏好和配置所在目录，迁移只切换数据库。

### 校验与错误
旧窗口写入返回 409。目标冲突、断盘和写入失败返回脱敏消息，保留旧库。

### 典型场景
首次启动默认下载，迁移成功后下次启动沿用新库。断盘时进入恢复界面。

### 测试
tests/smoke.py 核对版本、密钥隔离、迁移前后历史、旧标签页、选择取消和恢复。只用临时目录与模拟模型。

### 易错点
错误做法是让模型配置跟随 DB.with_name 移动，或断盘后调用可建库的 sqlite3.connect。正确做法是使用 locations.config 和 open_db，仅初始化新库时允许创建。

## 本地岗位库

- GET /jobs 按新增顺序倒序返回岗位。POST /jobs 复用 Host、Origin、JSON、请求体限制和 X-Library，返回保存后的单条记录。所有操作限于当前资料库，不抓取来源，不调用模型。
- 仅 title 必填。kind 默认「未知」。description 保留招聘原文，duties、required、preferred 是本人补充的多行文本，notes 仅供本人整理。来源 source 作为纯文本。字段上限见 jobs.py。
- 新增不传 id，编辑和删除带整数 id、version。删除须显式 delete=true。版本不匹配或记录已删除返回 409，不自动覆盖。同公司同名写入返回 409 和 duplicate=true，用户确认后可带 allowDuplicate=true 重试。
- jobs 表随 SQLite 备份。兼容旧库缺表，恢复后首次访问补建。经历 JSON 导出不包含岗位。使用 tests/jobs_smoke.py 检查升级、回改、重名、失效窗口、迁移与窄屏布局。

## 本地人岗匹配

GET /matching 返回当前资料库的岗位要求、个人贡献、选择、事实和核对记录。POST /matching 以 version 做乐观锁，action 为 fact、select 或 answer。三种操作均校验 X-Library，冲突返回 409。答案以岗位 ID、类型和文本的摘要区分。关联保存经历 ID 与版本，不复制个人内容。经历变更后不再使用失效证据。SQLite 迁移允许缺少 matching 表的旧库，存在时校验结构和行数。

## 岗位简历

/resumes 按资料库隔离。resumes 表按岗位和版本号区分草稿（0）及快照（正数）。在写事务内核对草稿修订号、岗位和素材版本、原话与标题，冲突不得覆盖。导出从已保存快照渲染，转义用户内容、禁止联网和脚本，目录写入独占创建。迁移兼容没有此表的旧库，并核对已有表。回归运行 tests/test_resumes.py 和 tests/resume_smoke.py。

## 投递管理

POST /applications 受本机来源和 X-Library 保护，支持 load、save、preview、delete。applications 表按记录编号保存独立快照，写事务内核对修订号。新建或换岗必须核对岗位版本，简历只能引用同一岗位正版本号或为空。岗位删除后允许更新原记录，保留原名称。预览复用本地转义模板。迁移兼容无此表的旧库。回归见 tests/applications_smoke.py。

投递接口的 practice 仅返回该次投递的练习目录与可选材料。savePractice 每次新增快照，readPractice、deletePractice 同时按投递和练习编号查询。校验投递修订号与资料库标识，保留原练习所用岗位与简历标签。在同一事务内删除投递和所属练习。迁移校验包含 practice_sessions，兼容旧库。tests/journey.py 从空库走完整流程，参数 360 验证窄屏。
