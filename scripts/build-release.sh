#!/bin/bash
# EchoFlow - 一键打包 + 可选上传脚本（适用于 macOS 开发机）
# 说明：
# - 默认读取 echoflow_desktop/package.json 的 version 作为版本号
# - 可通过 --version 指定版本号（不会改写 package.json，通过 electron-builder extraMetadata 注入）
# - 支持目标：mac, win, linux, all
# - 可选自动上传到服务器的 downloads 目录
#
# 用法示例：
#   ./scripts/build-release.sh --targets=mac,win --upload=user@1.2.3.4:/path/to/FocusFlow/downloads
#   ./scripts/build-release.sh --targets=mac --version=1.2.3
#   ./scripts/build-release.sh --targets=all --upload=user@host:/data/FocusFlow/downloads --version=1.2.4

set -euo pipefail

PROJECT_ROOT=$(cd "$(dirname "$0")/.." && pwd)
DESKTOP_DIR="$PROJECT_ROOT/echoflow_desktop"
OUTPUT_DIR="$PROJECT_ROOT/downloads"
RELEASE_DIR="$DESKTOP_DIR/release"
VERSION_LOG="$OUTPUT_DIR/VERSIONS.md"

# 默认值
TARGETS="mac"   # mac / win / linux / all
APP_VERSION=""
UPLOAD_TARGET=""  # user@host:/path/to/downloads

function usage() {
  cat <<EOF
用法: ./scripts/build-release.sh [--targets=mac,win,linux,all] [--version=1.2.3] [--upload=user@host:/path]

选项:
  --targets   逗号分隔，mac|win|linux|all，默认 mac
  --version   指定版本号；默认读取 echoflow_desktop/package.json 的 version
  --upload    可选，上传到服务器 downloads 目录，如 user@ip:/path/to/FocusFlow/downloads
EOF
}

# 参数解析
for arg in "$@"; do
  case $arg in
    --targets=*) TARGETS="${arg#*=}" ;;
    --version=*) APP_VERSION="${arg#*=}" ;;
    --upload=*)  UPLOAD_TARGET="${arg#*=}" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知参数: $arg"; usage; exit 1 ;;
  esac
done

# 检查平台
UNAME=$(uname -s)
if [ "$UNAME" != "Darwin" ]; then
  echo "❌ 本脚本面向 macOS。Windows 包在 macOS 需 Wine，Linux 包需额外依赖，请在 macOS 上执行。"
  exit 1
fi

# 读取默认版本
if [ -z "$APP_VERSION" ]; then
  APP_VERSION=$(node -p "require('$DESKTOP_DIR/package.json').version")
fi

# 输出信息
echo "======================================"
echo " EchoFlow Release Builder"
echo " Targets: $TARGETS"
echo " Version: $APP_VERSION"
if [ -n "$UPLOAD_TARGET" ]; then
  echo " Upload:  $UPLOAD_TARGET"
else
  echo " Upload:  (disabled)"
fi
echo "======================================"

# 准备目录
mkdir -p "$OUTPUT_DIR"
rm -rf "$RELEASE_DIR"

# 安装依赖并构建基础产物
cd "$DESKTOP_DIR"
echo "[1/4] npm ci"
npm ci

echo "[2/4] npm run build"
npm run build

# 构建函数
function build_target() {
  local target=$1
  echo "[3/4] electron-builder --$target (version=$APP_VERSION)"
  case $target in
    mac)
      npm run dist:mac -- --config.extraMetadata.version="$APP_VERSION"
      ;;
    win)
      echo "提示: 需要预先安装 Wine/mono/p7zip 才能在 macOS 构建 Windows 安装包。"
      npm run dist:win -- --config.extraMetadata.version="$APP_VERSION"
      ;;
    linux)
      npm run dist:linux -- --config.extraMetadata.version="$APP_VERSION"
      ;;
    *)
      echo "未知目标: $target"; exit 1 ;;
  esac
}

# 解析 targets
IFS=',' read -ra target_list <<< "$TARGETS"
if [ "$TARGETS" == "all" ]; then
  target_list=(mac win linux)
fi

for t in "${target_list[@]}"; do
  build_target "$t"
done

# 收集产物并复制到 downloads
echo "[4/4] 收集产物 -> $OUTPUT_DIR"
find "$OUTPUT_DIR" -type f ! -name '.gitkeep' -delete || true

find "$RELEASE_DIR" -maxdepth 1 -type f \
  \( -name "*.dmg" -o -name "*.zip" -o -name "*.exe" -o -name "*.AppImage" -o -name "*.deb" \) \
  -exec cp {} "$OUTPUT_DIR/" \;

echo "产物列表:"
ls -lh "$OUTPUT_DIR"

# 记录版本日志
DATE_STR=$(date '+%Y-%m-%d %H:%M:%S')
FILES=$(find "$OUTPUT_DIR" -maxdepth 1 -type f ! -name '.gitkeep' -exec basename {} \; | tr '\n' ' ')
{
  echo "### $APP_VERSION  ($DATE_STR)"
  echo "- targets: $TARGETS"
  echo "- files: $FILES"
  echo ""
} >> "$VERSION_LOG"

echo "版本日志已更新: $VERSION_LOG"

# 上传
if [ -n "$UPLOAD_TARGET" ]; then
  echo "上传到: $UPLOAD_TARGET"
  scp "$OUTPUT_DIR"/* "$UPLOAD_TARGET"/
  echo "上传完成"
fi

echo "======================================"
echo " Build Done"
echo " Version: $APP_VERSION"
echo " Files in: $OUTPUT_DIR"
if [ -n "$UPLOAD_TARGET" ]; then
  echo " Uploaded to: $UPLOAD_TARGET"
fi
echo "======================================"