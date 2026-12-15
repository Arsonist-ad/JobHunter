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
