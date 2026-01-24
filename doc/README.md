# EchoFlow - 智能记忆助手

EchoFlow 是一款智能屏幕记录与分析工具，帮助你回溯工作历史、生成 AI 日报。

## 🚀 服务器一键部署

### 前置要求
- 服务器安装 Docker & Docker Compose
- 开放端口: 80 (Web), 9000 (MinIO API), 9001 (MinIO 控制台)

### 部署步骤

```bash
# 1. 克隆项目
git clone <repo-url>
cd FocusFlow

# 2. 一键部署
./deploy.sh
```

部署脚本会自动:
- 检查 Docker 环境
- 创建配置文件 (首次需要编辑 API Key)
- 构建并启动所有服务

### 服务地址

| 服务 | 地址 | 说明 |
|-----|------|------|
| Web 面板 | http://你的服务器IP | 主界面 |
| 客户端下载 | http://你的服务器IP/download | 下载桌面客户端 |
| API 文档 | http://你的服务器IP/api/docs | Swagger 文档 |
| MinIO 控制台 | http://你的服务器IP:9001 | minioadmin/minioadmin |

---

## 📥 桌面客户端

### 下载安装

部署完成后，访问 `http://你的服务器IP/download` 下载对应系统的客户端：

- **macOS**: EchoFlow-1.0.0.dmg
- **macOS (M芯片)**: EchoFlow-1.0.0-arm64.dmg
- **Windows**: EchoFlow-Setup-1.0.0.exe

### 打包客户端 (开发者)

#### 前置要求
- Node.js 18+，npm 9+
- **建议在 macOS 上执行**（可产出 mac 包；Windows 包需 Wine；Linux 包需额外依赖）

#### 一键打包 + 可选上传
在仓库根目录执行：

```bash
# 常用：mac + win，自动上传到服务器 downloads 目录
./scripts/build-release.sh --targets=mac,win --upload=user@服务器IP:/path/to/FocusFlow/downloads

# 指定版本号（不改 package.json，临时注入）
./scripts/build-release.sh --targets=mac --version=1.2.3

# 全平台（需本机满足对应依赖）
./scripts/build-release.sh --targets=all
```

参数说明：
- `--targets`：mac | win | linux | all，逗号分隔
- `--version`：可选，覆盖本次构建版本号（默认读 `echoflow_desktop/package.json`）
- `--upload`：可选，上传到服务器目录，例如 `user@1.2.3.4:/path/to/FocusFlow/downloads`

#### 产物与版本记录
- 产物目录：`echoflow_desktop/release/`
- 已自动复制到仓库根目录 `downloads/`
- 版本日志：`downloads/VERSIONS.md`
- 典型文件名：
  - `EchoFlow-<version>.dmg` (macOS Intel)
  - `EchoFlow-<version>-arm64.dmg` (macOS Apple Silicon)
  - `EchoFlow-Setup-<version>.exe` (Windows)

#### Web 端下载
上传到服务器的 `downloads/` 目录后，用户可在 `http://服务器IP/download` 直接下载。

## 📱 使用流程

1. **注册账号** - 访问 Web 面板注册
2. **下载客户端** - 从 `/download` 页面下载安装
3. **登录客户端** - 使用同一账号登录
4. **开始录制** - 点击"开始录制"
5. **查看回放** - Web 面板或客户端查看
6. **AI 问答** - 搜索页面提问，支持多轮对话

---

## ⚙️ 配置说明

编辑 `echoflow_backend/.env` 文件：

### 🤖 LLM 配置（必须）

```env
# 提供商: gemini / openai / claude
LLM_PROVIDER=gemini
LLM_API_KEY=你的API密钥
LLM_MODEL=gemini-2.0-flash    # 或留空使用默认
LLM_BASE_URL=                 # 留空使用官方API，或填代理地址
```

**官方 API 获取**：
- Gemini: https://ai.google.dev/
- OpenAI: https://platform.openai.com/
- Claude: https://console.anthropic.com/

### 📊 Embedding 配置（语义搜索）

```env
EMBEDDING_PROVIDER=gemini     # gemini / openai
EMBEDDING_API_KEY=            # 留空则使用 LLM_API_KEY
EMBEDDING_MODEL=              # 留空使用默认
EMBEDDING_DIMENSION=768       # Gemini=768, OpenAI=1536
```

> 💡 如果代理不支持 Embedding，搜索会自动降级为关键词搜索

---

## 🔒 隐私保护

- **应用黑名单**: 指定应用激活时自动暂停录制
- **网站黑名单**: 浏览指定网站时自动暂停录制
- **隐私模式**: 一键暂停 15 分钟
- **手动删除**: 随时删除任意截图

---

## 📋 运维命令

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f api

# 停止服务
docker compose down

# 重启服务
docker compose restart

# 完全重置 (删除所有数据)
docker compose down -v
```

---

## 🏗️ 项目结构

```
FocusFlow/
├── echoflow_backend/    # Python 后端 (FastAPI)
├── echoflow_web/        # Web 前端 (React + Vite)
├── echoflow_desktop/    # 桌面客户端 (Electron)
├── downloads/           # 客户端安装包目录
├── scripts/             # 脚本目录
│   └── build-desktop.sh # 客户端打包脚本
├── deploy.sh            # 一键部署脚本
└── docker-compose.yml   # Docker 编排配置
```

---

## 🧠 AI 功能

### 视觉分析
- 每张截图自动调用视觉模型分析
- 针对编程、聊天、浏览、文档等场景提供详细描述

### 智能问答 (多轮对话)
- 会话持久化，支持随时切换
- 流式思考展示 (意图识别 → 检索策略 → 生成回答)
- 相关截图自动关联

### 智能日报
- Map-Reduce 策略处理大量数据
- 自动提取关键成就、时间分布、效率洞察

---

## 📝 技术栈

- **后端**: Python, FastAPI, PostgreSQL, Redis, Celery
- **AI**: Gemini/OpenAI/Claude (视觉+文本+Embedding)
- **前端**: React, Vite, Tailwind CSS
- **桌面**: Electron, TypeScript
- **存储**: MinIO (S3 兼容), pgvector (向量搜索)

## 📄 License

MIT
