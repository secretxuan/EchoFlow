# 文件树与简短描述 (包含全部文件)

## 根目录
- `.gitignore`: Git 忽略规则
- `deploy.sh`: 一键部署脚本
- `docker-compose.yml`: 全栈编排 (api/web/worker/scheduler/db/redis/minio)
- `start.sh`: 启动辅助脚本
- `README.md`: 请参考 `doc/README.md` (根目录保留占位，可忽略)
- `技术文档.md`: 已迁移到 `doc/技术文档.md`
- `产品需求文档.md`: 已迁移到 `doc/产品需求文档.md`
- `downloads/`: 客户端安装包目录
  - `.gitkeep`: 占位
- `scripts/`: 脚本目录
  - `build-desktop.sh`: 旧版桌面打包脚本
  - `build-release.sh`: 新版跨平台打包+可选上传脚本
- `.codebuddy/`: 计划与元数据
  - `plans/` 及多份计划 markdown
- `.cursor/`: 编辑器配置
- `.ftp/`: FTP 配置

## doc/
- `README.md`: 项目总览与部署、打包、配置指南
- `技术文档.md`: 技术架构与实现细节
- `产品需求文档.md`: PRD
- `FILE_TREE.md`: 本文件，包含全量文件描述

## echoflow_backend/
- `.env`: 实际环境变量 (本地)
- `.env.example`: 环境变量模板
- `.gitignore`: 忽略规则
- `alembic.ini`: Alembic 配置
- `celerybeat-schedule`: Celery beat 本地调度文件
- `docker-compose.yml`: 后端独立编排
- `Dockerfile`: 后端镜像构建文件
- `requirements.txt`: Python 依赖
- `docker/init-db.sql`: 初始化 SQL (pgvector 等)
- `alembic/`: 迁移目录
  - `env.py`: Alembic 环境脚本
  - `script.py.mako`: 模板
  - `versions/001_initial.py`: 初始表结构
  - `versions/002_update_embedding_dimension.py`: 嵌入维度更新
  - `versions/003_add_chat_sessions.py`: 聊天会话/消息表
- `app/`: 应用代码
  - `__init__.py`: 包初始化
  - `main.py`: FastAPI 入口
  - `agents/`: Agent 实现
    - `__init__.py`: 导出
    - `autonomous_search_agent.py`: 自主搜索智能体
    - `chat_agent.py`: 聊天智能体
    - `report_agent.py`: 日报智能体
    - `search_agent.py`: 搜索智能体（含流式思考）
  - `api/`: 路由层
    - `__init__.py`
    - `auth.py`: 认证接口
    - `capture.py`: 上传/截屏元数据接口
    - `reports.py`: 日报接口
    - `search.py`: 搜索/问答接口（含 SSE）
    - `timeline.py`: 时间轴接口
    - `users.py`: 用户接口
  - `core/`: 核心架构模块
    - `__init__.py`
    - `config.py`: 配置加载
    - `deps.py`: 依赖注入
    - `exceptions.py`: 自定义异常
    - `security.py`: 安全/加密
    - `agent/`: 智能体基类与解析
      - `__init__.py`, `autonomous.py`, `base.py`, `output_parser.py`
    - `memory/`: 记忆系统
      - `__init__.py`, `base.py`, `long_term.py`, `scratchpad.py`, `short_term.py`
    - `planning/`: 规划与评估
      - `__init__.py`, `critic.py`, `planner.py`
    - `prompt/`: 提示词
      - `__init__.py`, `personas.py`, `templates.py` (含 VISUAL_ANALYSIS_PROMPT 统一管理截图描述提示词)
    - `schema/`: 数据结构
      - `__init__.py`, `action.py`, `message.py`
    - `tools/`: 工具体系
      - `__init__.py`, `base.py`, `registry.py`
      - `inventory/`: 搜索相关工具
        - `__init__.py`, `search_tools.py`
  - `domain/`: 领域模型与 Schema
    - `__init__.py`
    - `models.py`: SQLAlchemy 模型（含 chat extra_data）
    - `schemas.py`: Pydantic Schema
  - `infrastructure/`: 外部依赖实现
    - `__init__.py`
    - `database.py`: DB 会话
    - `llm/`: LLM 客户端
      - `__init__.py`, `base.py`, `claude.py`, `factory.py`, `gemini.py`, `openai.py`, `openai_compat.py`
    - `repositories/`: 仓储实现
      - `__init__.py`, `chat.py`, `device.py`, `event.py`, `otp.py`, `report.py`, `user.py`
    - `storage/`: 对象存储
      - `__init__.py`, `minio.py`
  - `interfaces/`: 抽象接口
    - `__init__.py`, `llm.py`, `repositories.py`, `storage.py`
  - `services/`: 业务服务
    - `__init__.py`, `auth.py`, `capture.py`, `report.py`, `search.py`, `timeline.py`
  - `worker/`: 异步任务
    - `__init__.py`, `celery_app.py`, `tasks.py`

## echoflow_web/
- `.gitignore`: 忽略规则
- `Dockerfile`: 前端构建 -> Nginx
- `index.html`: Vite HTML 入口
- `nginx.conf`: Nginx 配置 (含 /downloads 暴露、SSE 配置)
- `package.json`, `package-lock.json`: 前端依赖
- `postcss.config.js`, `tailwind.config.js`: 构建配置
- `tsconfig*.json`: TypeScript 配置
- `vite.config.ts`: Vite 配置
- `dist/`: 前端构建产物
  - `index.html`: 生成入口
  - `assets/`: 构建的 JS/CSS
- `src/`: 源码
  - `App.tsx`: 路由与下载页注册
  - `index.css`: 全局样式
  - `main.tsx`: 入口挂载
  - `components/`: 组件
    - `AskAIModal.tsx`: AI 问答弹窗
    - `Button.tsx`: 按钮组件
    - `Card.tsx`: 卡片组件
    - `ImageModal.tsx`: 图片放大
    - `Input.tsx`: 输入框
    - `Layout.tsx`: 布局/侧边栏（含下载按钮跳转）
    - `Toast.tsx`: 全局提示
  - `lib/`: 工具库
    - `api.ts`: axios 封装
    - `utils.ts`: 工具函数
  - `pages/`: 页面
    - `Download.tsx`: 客户端下载页
    - `Home.tsx`: 首页/概览
    - `Login.tsx`: 登录
    - `Report.tsx`: 日报
    - `Search.tsx`: 搜索/多轮问答
    - `Settings.tsx`: 设置
    - `Timeline.tsx`: 时间轴
  - `stores/`: Zustand 状态
    - `auth.ts`: 认证状态
    - `toast.ts`: 全局提示

## echoflow_desktop/
- `.gitignore`: 忽略
- `package.json`, `package-lock.json`: 桌面端依赖
- `tsconfig*.json`: TS 配置
- `vite.config.ts`: 构建配置
- `assets/`: 图标资源
- `dist/`: 构建产物 (main/renderer/assets)
- `src/`: 源码
  - `main/`: 主进程
    - `main.ts`: Electron 入口，窗口/菜单
    - `preload.ts`: 预加载桥接
    - `services/`: 主进程服务
      - `capture.ts`: 截屏与去重
      - `privacy.ts`: 隐私控制
      - `types.ts`: 类型定义
      - `upload.ts`: 上传逻辑
  - `renderer/`: 渲染进程
    - `App.tsx`: 搜索/会话 UI (多轮、SSE)
    - `index.html`, `main.tsx`: 前端入口
    - `index.css`, `styles.css`: 样式
  - `types/`: 类型声明
    - `image-hash.d.ts`, `screenshot-desktop.d.ts`

## scripts/
- `build-desktop.sh`: 基础打包脚本
- `build-release.sh`: 跨平台打包，支持 --targets/--version/--upload，自动写版本日志

## downloads/
- `.gitkeep`: 占位 (放置构建安装包)
- `VERSIONS.md`: 版本记录 (生成后会追加)

## .codebuddy/
- `plans/*.md`: 历史计划文档

## .cursor/
- `rules/`: 编辑器规则

## .ftp/
- `vision-code.json`: FTP 配置

## start.sh
- 本地启动脚本（包装 docker-compose 或服务启动）
