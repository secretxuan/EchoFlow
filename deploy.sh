#!/bin/bash
# EchoFlow 一键部署脚本
# 使用方法: ./deploy.sh

set -e

echo "======================================"
echo "     EchoFlow 一键部署脚本"
echo "======================================"
echo ""

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ 错误: 未安装 Docker"
    echo "请先安装 Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

if ! command -v docker compose &> /dev/null; then
    echo "❌ 错误: 未安装 Docker Compose"
    exit 1
fi

echo "✓ Docker 已安装"

# 检查环境配置
if [ ! -f "echoflow_backend/.env" ]; then
    echo ""
    echo "⚠️  未找到环境配置文件"
    echo "正在从模板创建..."
    cp echoflow_backend/.env.example echoflow_backend/.env
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "⚠️  重要: 请编辑 echoflow_backend/.env"
    echo "   配置你的 LLM API Key"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    echo "最小配置示例:"
    echo "  LLM_PROVIDER=gemini"
    echo "  LLM_API_KEY=your-api-key-here"
    echo ""
    read -p "配置完成后按 Enter 继续..."
fi

# 创建必要目录
echo ""
echo "[1/4] 创建目录..."
mkdir -p downloads

# 停止旧容器
echo ""
echo "[2/4] 停止旧服务..."
docker compose down 2>/dev/null || true

# 构建并启动
echo ""
echo "[3/4] 构建并启动服务..."
docker compose up -d --build

# 等待服务就绪
echo ""
echo "[4/4] 等待服务就绪..."
sleep 10

# 检查服务状态
echo ""
echo "======================================"
echo "        服务状态"
echo "======================================"
docker compose ps

echo ""
echo "======================================"
echo "        部署完成!"
echo "======================================"
echo ""
echo "访问地址:"
echo "  📱 Web 面板:     http://localhost"
echo "  📥 客户端下载:    http://localhost/download"
echo "  📚 API 文档:     http://localhost/api/docs"
echo "  💾 MinIO 控制台: http://localhost:9001"
echo "     (账号: minioadmin / 密码: minioadmin)"
echo ""
echo "常用命令:"
echo "  查看日志:    docker compose logs -f"
echo "  停止服务:    docker compose down"
echo "  重启服务:    docker compose restart"
echo ""
echo "客户端打包 (在开发机上执行):"
echo "  ./scripts/build-desktop.sh mac   # macOS"
echo "  ./scripts/build-desktop.sh win   # Windows"
echo ""
