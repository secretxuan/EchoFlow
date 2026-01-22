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

# 2. 配置 AI API Key
cp echoflow_backend/env.example echoflow_backend/.env
# 编辑 .env 文件，设置 LLM_API_KEY

# 3. 启动所有服务
./start.sh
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
2. **安装桌面客户端** - 运行桌面客户端并登录
3. **开始录制** - 桌面客户端自动录制屏幕
4. **查看回放** - Web 面板查看时间轴、搜索历史
5. **生成日报** - AI 自动生成工作日报

## 🏗️ 项目结构

```
FocusFlow/
├── echoflow_backend/    # Python 后端 (FastAPI)
├── echoflow_web/        # Web 前端 (React + Vite)
├── echoflow_desktop/    # 桌面客户端 (Electron)
├── docker-compose.yml   # Docker 部署配置
└── start.sh             # 一键启动脚本
```

## ⚙️ 配置说明

### 环境变量 (echoflow_backend/.env)

```env
# LLM 配置 (必须)
LLM_PROVIDER=gemini           # gemini / openai / claude
LLM_API_KEY=your-api-key      # API Key
LLM_MODEL=gemini-2.0-flash    # 模型名称
LLM_BASE_URL=                 # 可选，自定义 API 地址

# Embedding 配置
EMBEDDING_PROVIDER=gemini
EMBEDDING_API_KEY=            # 留空则使用 LLM_API_KEY
```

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

## 📝 技术栈

- **后端**: Python, FastAPI, PostgreSQL, Redis, Celery
- **AI**: LangChain, LangGraph, Gemini/OpenAI/Claude
- **前端**: React, Vite, Tailwind CSS, Zustand
- **桌面**: Electron, TypeScript
- **存储**: MinIO (S3 兼容), pgvector

## 📄 License

MIT
