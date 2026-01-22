# EchoFlow - 智能记忆助手

EchoFlow 是一款基于 AI 视觉语义分析的全平台记忆增强与效率洞察工具。通过后台静默录制屏幕活动，利用云端大模型进行语义理解，帮助用户搜索历史记忆、分析工作状态，并生成高度定制化的智能日报。

## 🚀 核心功能

- **全知记忆**: 通过描述画面内容搜索历史操作瞬间
- **智能日报**: AI 自动生成结构化的每日工作报告
- **语义搜索**: 使用自然语言搜索屏幕历史
- **隐私光环**: AI 自动识别敏感信息并本地脱敏

## 📦 项目结构

```
FocusFlow/
├── echoflow_backend/    # 后端 API 服务 (FastAPI + Python)
├── echoflow_web/        # Web Dashboard (React + TypeScript)
└── echoflow_desktop/    # 桌面客户端 (Electron)
```

## 🛠️ 技术栈

### 后端
- **框架**: Python 3.11+ / FastAPI
- **数据库**: PostgreSQL + pgvector (向量搜索)
- **缓存/队列**: Redis + Celery
- **存储**: MinIO (S3 兼容)
- **AI**: 支持 Gemini / OpenAI / Claude

### 前端
- **框架**: React 18 + TypeScript
- **UI**: Tailwind CSS (Neo-Glassmorphism 风格)
- **状态管理**: Zustand
- **动画**: Framer Motion

### 桌面端
- **框架**: Electron
- **截图**: screenshot-desktop
- **本地 OCR**: Tesseract.js

## 🚀 快速开始

### 1. 启动后端服务

```bash
cd echoflow_backend

# 复制环境配置
cp env.example .env

# 编辑 .env 文件，配置 LLM API Key
# LLM_PROVIDER=gemini
# LLM_API_KEY=your-api-key

# 启动所有服务
# 注意：新版本 Docker Desktop 使用 'docker compose'（无连字符）
# 如果 'docker compose' 不可用，请使用 'docker-compose'
docker compose up -d
# 或: docker-compose up -d

# 查看日志
docker compose logs -f web
# 或: docker-compose logs -f web
```

后端服务将在以下端口运行:
- API: http://localhost:8000
- API 文档: http://localhost:8000/api/v1/docs
- MinIO 控制台: http://localhost:9001

### 2. 启动 Web Dashboard

```bash
cd echoflow_web

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

Web 界面将在 http://localhost:5173 运行

### 3. 启动桌面客户端 (可选)

```bash
cd echoflow_desktop

# 安装依赖
npm install

# 开发模式
npm run dev

# 打包
npm run dist
```

## ⚙️ 配置说明

### LLM 配置

在 `.env` 文件中配置 LLM 提供商:

```env
# 支持: gemini / openai / claude
LLM_PROVIDER=gemini
LLM_API_KEY=your-api-key

# 可选: 自定义模型
LLM_MODEL=gemini-2.0-flash

# 可选: 自定义 API 端点
LLM_BASE_URL=
```

### 数据库配置

默认使用 Docker Compose 中的 PostgreSQL，也可以自定义:

```env
DATABASE_URL=postgresql+asyncpg://echo:flowpass@localhost:5432/echoflow
```

## 📡 API 端点

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/v1/auth/register` | POST | 用户注册 |
| `/api/v1/auth/login` | POST | 用户登录 |
| `/api/v1/capture/upload` | POST | 上传截图帧 |
| `/api/v1/timeline/frames` | GET | 获取时间轴帧 |
| `/api/v1/reports/generate` | POST | 生成 AI 日报 |
| `/api/v1/search` | POST | 语义搜索 |
| `/api/v1/search/ask` | POST | AI 问答 |

完整 API 文档请访问: http://localhost:8000/api/v1/docs

## 🔒 隐私保护

- **应用黑名单**: 指定应用激活时暂停录制
- **域名黑名单**: 访问指定网站时暂停录制
- **自动脱敏**: AI 检测信用卡号、密码框等敏感信息并模糊处理
- **手动删除**: 可随时删除任意时间段的记录

## 📝 开发说明

### 数据库迁移

```bash
cd echoflow_backend

# 生成迁移脚本
alembic revision --autogenerate -m "description"

# 执行迁移
alembic upgrade head
```

### 后端测试

```bash
cd echoflow_backend
pytest
```

### 前端构建

```bash
cd echoflow_web
npm run build
```

## 📄 许可证

MIT License

---

**EchoFlow** - 让每一刻都可追溯 ✨

