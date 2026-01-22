#!/bin/bash

# EchoFlow 一键启动脚本
# 使用方法: ./start.sh

set -e

echo "🚀 EchoFlow 启动中..."
echo ""

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ 请先安装 Docker"
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ 请先安装 Docker Compose"
    exit 1
fi

# 检查 .env 文件
if [ ! -f "echoflow_backend/.env" ]; then
    echo "📝 创建 .env 配置文件..."
    cp echoflow_backend/env.example echoflow_backend/.env
    echo -e "${YELLOW}⚠️  请编辑 echoflow_backend/.env 配置 LLM API Key${NC}"
fi

# 启动服务
echo "🐳 启动 Docker 服务..."
docker compose up -d --build

# 等待服务启动
echo ""
echo "⏳ 等待服务启动..."
sleep 10

# 运行数据库迁移
echo "📦 运行数据库迁移..."
docker compose exec -T api alembic upgrade head 2>/dev/null || echo "迁移可能已完成"

echo ""
echo -e "${GREEN}✅ EchoFlow 启动成功!${NC}"
echo ""
echo "📱 访问地址:"
echo "   - Web 面板: http://localhost"
echo "   - API 文档: http://localhost/api/docs"
echo "   - MinIO 控制台: http://localhost:9001 (minioadmin/minioadmin)"
echo ""
echo "🖥️  桌面客户端:"
echo "   cd echoflow_desktop && npm install && npm start"
echo ""
echo "📋 常用命令:"
echo "   查看日志: docker compose logs -f"
echo "   停止服务: docker compose down"
echo "   重启服务: docker compose restart"

