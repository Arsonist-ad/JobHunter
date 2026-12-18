# JobHunter

[产品范围](docs/product.md) · [开发路线图](ROADMAP.md) · [参与开发和跨设备接入](CONTRIBUTING.md) · [架构](docs/architecture.md) · [隐私](docs/privacy.md)

面向大学生的本地求职助手。随手记下课程、项目、实习、比赛或社团经历，逐步整理成可以写进简历的素材。当前为开发预览版，界面中仍使用代号 A。

**Agent 首次进入项目请先读 [AGENTS.md](AGENTS.md) 和 [接入指南](docs/start-here.md)。** 新成员只需[给助手发一句话](docs/start-here.md#第一次接入)。

## 第一次试用

安装 Node.js（建议 22.12 或更新的 LTS 版本）和 Python 3.10 或更新版本。下载并解压仓库，在项目根目录打开终端，依次运行：

```sh
npm ci
npm run build
python3 start.py
```

Windows 可以用 `python start.py` 启动。浏览器会打开 [本机页面](http://127.0.0.1:8767/)。使用时保持终端开启，结束时按 Ctrl+C。后续启动只需运行最后一条命令，更新前端代码后需重新构建。

## 不用 API Key 也能试

1. 填写或跳过基本资料。在首页输入「NovaArk，团队上线了试玩版，我负责用 Godot 制作场景」。
2. 回答或跳过追问，核对经历并点选技能，保存到经历库。
3. 再输入「NovaArk 上线了，我用 Python 分析了玩家反馈」，点击「补充到」核对合并稿。
4. 在经历库按技能筛选，打开记录查看历史版本。在简历素材页勾选经历，复制个人贡献。

目前可整理简历素材。岗位匹配、完整简历导出和自动投递仍在规划中。

## 测试模型连接

「检查网络」只建立连接，不发送密钥或调用模型。「测试模型连接」需确认后才发送一条固定短消息，可能计费。测试不保存配置。请只使用可信服务地址。

## 数据和 AI

- 档案默认存放在用户主目录下的 `.a-career/records.db`。页面右上角「本地存储」展开「数据存放位置」可选择资料库及 JSON 导出文件夹。迁移校验后立即切换，原库保留，其他页面需刷新。文件夹选择需要桌面环境和 Python Tk。未保存的草稿刷新后会丢失。
- 可选用兼容 Chat Completions 的 API 或已登录的本机 Codex。使用 AI 会向所选服务发送当前经历、问答或待润色内容，可能消耗额度。基本资料需另行勾选授权。
- 选择记住 API Key 后，密钥以明文保存在原启动目录的 `model.json` 中。请勿分享这个目录、密钥或个人经历导出文件。

## 开发工具

协作配置来自 [Trellis](https://github.com/mindfold-ai/Trellis) 0.6.17。来源、修改和上游许可见 [开发工具说明](.trellis/NOTICE.md)。普通使用无需安装 Codex 或 Trellis。

## 制作岗位简历

先保存岗位和含本人贡献的经历。在「简历素材」点「制作岗位简历」，选岗位、补选经历、修改并核对内容。也可以先在人岗匹配中关联证据，从预览进入。保存草稿后可下次继续，另存版本后可回看和导出。全程可关闭 AI。

直接下载 PDF 或保存到本地导出目录需要 Playwright 和 Chromium。可在项目 .venv 内执行 `python -m pip install -r tests/requirements.txt` 和 `python -m playwright install chromium`。启动解释器缺少 Playwright 时会尝试项目 .venv。Linux 请确保有中文字体及浏览器系统依赖。也可使用系统打印另存 PDF，选择 A4、关闭页眉页脚，按打印预览检查分页。
