# EchoFlow - 智能记忆助手

EchoFlow 是一款智能屏幕记录与分析工具，帮助你回溯工作历史、生成 AI 日报。

## 🚀 快速开始

### 前置要求
- Docker & Docker Compose
- Node.js 18+ (用于桌面客户端)

### 一键部署

```bash
# 1. 克隆项目
git clone <repo-url>
cd FocusFlow

# 2. 配置环境变量
cp echoflow_backend/.env.example echoflow_backend/.env
# 编辑 .env 文件，配置你的 AI API（见下方配置说明）

# 3. 启动所有服务
docker compose up -d --build
```

服务启动后：
- **Web 面板**: http://localhost
- **API 文档**: http://localhost/api/docs
- **MinIO 控制台**: http://localhost:9001 (minioadmin/minioadmin)

### 启动桌面客户端

```bash
cd echoflow_desktop
npm install
npm start
```

## 📱 使用流程

1. **注册账号** - 打开 http://localhost，点击注册
2. **启动桌面客户端** - 运行桌面客户端并登录同一账号
3. **开始录制** - 点击"开始录制"，客户端自动截屏上传
4. **查看回放** - Web 面板查看时间轴、搜索历史
5. **生成日报** - 点击"生成日报"，AI 自动分析生成

## 🏗️ 项目结构

```
FocusFlow/
├── echoflow_backend/    # Python 后端 (FastAPI)
├── echoflow_web/        # Web 前端 (React + Vite)
├── echoflow_desktop/    # 桌面客户端 (Electron)
└── docker-compose.yml   # Docker 部署配置
```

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

**代理服务示例**：
```env
LLM_PROVIDER=gemini           # 即使用代理也要写 gemini/openai
LLM_API_KEY=your-proxy-key
LLM_MODEL=gemini-3-flash
LLM_BASE_URL=https://proxy.company.com/api
```

### 📊 Embedding 配置（语义搜索）

```env
EMBEDDING_PROVIDER=gemini     # gemini / openai
EMBEDDING_API_KEY=            # 留空则使用 LLM_API_KEY
EMBEDDING_MODEL=              # 留空使用默认，或填你的模型名
EMBEDDING_BASE_URL=           # 留空则使用 LLM_BASE_URL
EMBEDDING_DIMENSION=768       # Gemini=768, OpenAI=1536
```

> 💡 如果代理不支持 Embedding，搜索会自动降级为关键词搜索

### 桌面客户端设置

启动客户端后，可以设置：
- **API 地址**: 默认 http://localhost/api/v1
- **截图间隔**: 3秒 / 5秒 / 10秒 / 30秒 / 1分钟

## 🔒 隐私保护

- **应用黑名单**: 指定应用激活时自动暂停录制
- **网站黑名单**: 浏览指定网站时自动暂停录制
- **隐私模式**: 一键暂停 15 分钟
- **手动删除**: 随时删除任意截图

## 📋 常用命令

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f

# 停止服务
docker compose down

# 重启服务
docker compose restart

# 完全重置 (删除数据)
docker compose down -v
```

## 🛠️ 开发模式

### 后端开发

```bash
cd echoflow_backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Web 前端开发

```bash
cd echoflow_web
npm install
npm run dev
```

### 桌面客户端开发

```bash
cd echoflow_desktop
npm install
npm run dev      # 启动 Vite
npm start        # 启动 Electron
```

## 🧠 AI 功能

### 视觉分析
- 每张截图上传时自动调用视觉模型分析
- 识别应用程序、屏幕内容、用户活动类型
- 生成结构化描述，用于搜索和日报生成
- **详细场景描述**: 针对编程、聊天、浏览、文档、设计等场景提供 2-3 句详细描述

### 语义搜索
- 使用 Embedding 向量进行相似度搜索
- 支持自然语言查询（如"昨天写的那段代码"）
- 自动降级为关键词搜索（当 Embedding 不可用时）

### 智能问答 (多轮对话)
- **会话持久化**: 对话历史自动保存，支持随时切换
- **流式思考展示**: 实时显示 AI 推理过程（意图识别、检索策略、数据统计）
- **自适应检索**: 根据问题类型自动选择全量检索或关键词检索
- **相关截图关联**: 答案关联相关的屏幕截图

### 智能日报
- **Map-Reduce 策略**: 按小时分块处理大量数据
- **AI 摘要**: 自动提取关键成就、时间分布、效率洞察
- **定时生成**: 每天自动生成，也可手动触发

## 📝 技术栈

- **后端**: Python, FastAPI, PostgreSQL, Redis, Celery
- **AI**: Gemini/OpenAI/Claude (视觉+文本+Embedding)
- **前端**: React, Vite, Tailwind CSS, Zustand
- **桌面**: Electron, TypeScript
- **存储**: MinIO (S3 兼容), pgvector (向量搜索)

## 📄 License

MIT
