#!/bin/bash
# EchoFlow 桌面客户端打包脚本
# 使用方法: ./scripts/build-desktop.sh [mac|win|all]

set -e

cd "$(dirname "$0")/.."
PROJECT_ROOT=$(pwd)
DESKTOP_DIR="$PROJECT_ROOT/echoflow_desktop"
OUTPUT_DIR="$PROJECT_ROOT/downloads"

echo "======================================"
echo "  EchoFlow Desktop Client Builder"
echo "======================================"

# 确保目录存在
mkdir -p "$OUTPUT_DIR"

# 进入桌面客户端目录
cd "$DESKTOP_DIR"

# 安装依赖
echo ""
echo "[1/4] Installing dependencies..."
npm ci

# 构建应用
echo ""
echo "[2/4] Building application..."
npm run build

# 打包
TARGET=${1:-all}

case $TARGET in
  mac)
    echo ""
    echo "[3/4] Packaging for macOS..."
    npm run dist:mac
    ;;
  win)
    echo ""
    echo "[3/4] Packaging for Windows..."
    npm run dist:win
    ;;
  all)
    echo ""
    echo "[3/4] Packaging for all platforms..."
    npm run dist
    ;;
  *)
    echo "Unknown target: $TARGET"
    echo "Usage: ./scripts/build-desktop.sh [mac|win|all]"
    exit 1
    ;;
esac

# 复制到下载目录
echo ""
echo "[4/4] Copying to downloads directory..."

if [ -d "$DESKTOP_DIR/release" ]; then
  # macOS
  find "$DESKTOP_DIR/release" -name "*.dmg" -exec cp {} "$OUTPUT_DIR/" \;
  find "$DESKTOP_DIR/release" -name "*.zip" -exec cp {} "$OUTPUT_DIR/" \;
  
  # Windows
  find "$DESKTOP_DIR/release" -name "*.exe" -exec cp {} "$OUTPUT_DIR/" \;
  
  # Linux
  find "$DESKTOP_DIR/release" -name "*.AppImage" -exec cp {} "$OUTPUT_DIR/" \;
  find "$DESKTOP_DIR/release" -name "*.deb" -exec cp {} "$OUTPUT_DIR/" \;
fi

echo ""
echo "======================================"
echo "  Build Complete!"
echo "======================================"
echo ""
echo "Output files in: $OUTPUT_DIR"
ls -la "$OUTPUT_DIR"
