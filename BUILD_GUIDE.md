# EchoFlow 桌面客户端打包与分发指南

## 概述

本文档说明如何为 EchoFlow 桌面客户端打包安装程序，并通过 Web 端提供下载。

---

## 快速开始

### 一键打包所有平台

```bash
cd echoflow_desktop
npm install           # 首次需安装依赖
npm run dist:all      # 构建 + 打包 macOS/Windows + 自动清理
```

生成的文件位于 `downloads/`：
- `EchoFlow-1.0.0.dmg` (macOS Intel)
- `EchoFlow-1.0.0-arm64.dmg` (macOS Apple Silicon)
- `EchoFlow-Setup-1.0.0.exe` (Windows)

---

## 详细步骤

### 1. 前置准备

**环境要求：**
- Node.js 18+
- macOS（推荐，可跨平台打包 Windows）
- 磁盘空间 5GB+（Electron 二进制较大）

**依赖安装：**
```bash
cd echoflow_desktop
npm install
```

### 2. 配置后端 API 地址

桌面客户端已内置默认后端地址 `http://111.231.174.58/api/v1`（通过前端 Nginx 反代）。如需修改：

**主进程默认值：**
```typescript
// echoflow_desktop/src/main/main.ts
store.defaults({
  apiBaseUrl: 'http://your-server/api/v1',  // 修改此处
  // ...
})
```

**渲染层默认值：**
```typescript
// echoflow_desktop/src/renderer/App.tsx
const [settings, setSettings] = useState<Settings>({
  apiBaseUrl: 'http://your-server/api/v1',  // 修改此处
  // ...
})
```

**CSP 白名单：**
```html
<!-- echoflow_desktop/src/renderer/index.html -->
<meta http-equiv="Content-Security-Policy" 
      content="... connect-src 'self' http://your-server ...">
```

### 3. 构建代码

```bash
npm run build
```

等价于：
```bash
npm run clean           # 清理旧产物
npm run build:main      # 编译主进程 TypeScript → dist/main/
npm run build:renderer  # 打包渲染层 React → dist/renderer/
```

### 4. 打包安装程序

**分平台打包：**
```bash
npm run dist:mac    # macOS (x64 + arm64)
npm run dist:win    # Windows (x64)
```

**一键打包：**
```bash
npm run dist:all    # = build + dist:mac + dist:win + postbuild
```

### 5. 清理与重命名

```bash
npm run postbuild
```

自动执行：
- 将 `EchoFlow-1.0.0-x64.dmg` 重命名为 `EchoFlow-1.0.0.dmg`
- 删除 `.blockmap`、`mac*/`、`win-unpacked/`、`builder-debug.yml`

---

## Web 端集成

### Docker 自动映射

`docker-compose.yml` 已配置：
```yaml
frontend:
  volumes:
    - ./downloads:/usr/share/nginx/downloads:ro
```

启动服务：
```bash
docker-compose up -d --build frontend
```

### 访问测试

- **下载页面**：`http://your-server/download`
- **直接下载**：`http://your-server/downloads/EchoFlow-1.0.0.dmg`

### 文件命名要求

Web 端 `echoflow_web/src/pages/Download.tsx` 硬编码了文件名：
```typescript
const downloadOptions = [
  { filename: 'EchoFlow-1.0.0.dmg' },           // macOS Intel
  { filename: 'EchoFlow-1.0.0-arm64.dmg' },     // macOS ARM
  { filename: 'EchoFlow-Setup-1.0.0.exe' },     // Windows
]
```

**版本更新流程：**
1. 修改 `echoflow_desktop/package.json` 的 `version`
2. 同步更新 `echoflow_web/src/pages/Download.tsx` 的 `APP_VERSION`
3. 重新打包客户端
4. 重启前端容器

---

## 版本发布

### 方案 1：Docker 卷挂载（当前）

**优点**：用户直接从自己服务器下载，无需第三方平台  
**缺点**：安装包较大（~300MB），部署时需上传

**流程**：
```bash
# 1. 本地打包
cd echoflow_desktop && npm run dist:all

# 2. 上传到服务器
scp downloads/*.{dmg,exe} your-server:/path/to/FocusFlow/downloads/

# 3. 重启服务（如果需要）
docker-compose restart frontend
```

### 方案 2：GitHub Release（推荐）

**优点**：利用 GitHub CDN，节省服务器带宽和存储  
**缺点**：需要公开仓库或 GitHub Pro

**流程**：
```bash
# 1. 打包
npm run dist:all

# 2. 创建 Tag
git tag v1.0.0
git push origin v1.0.0

# 3. 在 GitHub 创建 Release
# - 选择 tag v1.0.0
# - 上传 downloads/ 下的三个安装包
# - 发布

# 4. 修改 Web 端下载逻辑（可选）
# echoflow_web/src/pages/Download.tsx
const handleDownload = (filename: string) => {
  window.open(
    `https://github.com/your-repo/releases/download/v1.0.0/${filename}`, 
    '_blank'
  )
}
```

---

## 签名与公证

### macOS 签名

**未签名影响**：首次打开时 macOS 会提示"无法验证开发者"，用户需右键点击 → 打开。

**解决方案**：
1. 购买 Apple Developer 账号（$99/年）
2. 申请 Developer ID Application 证书
3. 配置 `package.json`：
```json
{
  "build": {
    "mac": {
      "identity": "Developer ID Application: Your Name (TEAM_ID)"
    }
  }
}
```

### Windows 签名

**未签名影响**：SmartScreen 会警告"未知发布者"。

**解决方案**：
1. 购买代码签名证书（如 DigiCert，~$500/年）
2. 配置 `package.json`：
```json
{
  "build": {
    "win": {
      "certificateFile": "path/to/cert.pfx",
      "certificatePassword": "password"
    }
  }
}
```

---

## 常见问题

### Q1: TypeScript 编译没有输出？
**A:** 删除 `tsconfig.main.tsbuildinfo` 并确保 `tsconfig.main.json` 中 `composite: false`。

### Q2: Vite 构建报错 "invalid-first-character-of-tag-name"？
**A:** 确保 `vite.config.ts` 中 `emptyOutDir: false`，避免删除 `dist/main/`。

### Q3: 文件名不匹配 Web 端期望？
**A:** 检查 `package.json` 中 `build.dmg.artifactName` 和 `build.win.artifactName`，运行 `npm run postbuild` 重命名。

### Q4: 下载时浏览器提示"无法安全下载"？
**A:** 需要代码签名证书，或指导用户手动授权（设置 → 安全性与隐私）。

### Q5: 交叉编译 Windows 失败（macOS 上）？
**A:** Electron Builder 会自动下载 wine，首次较慢。确保网络畅通，或手动下载 wine 缓存。

---

## 相关文件清单

### 核心配置
- `echoflow_desktop/package.json` - 打包配置与脚本
- `echoflow_desktop/tsconfig.main.json` - 主进程 TS 配置
- `echoflow_desktop/vite.config.ts` - 渲染层构建配置

### 源代码
- `echoflow_desktop/src/main/main.ts` - 主进程入口（包含 API 地址）
- `echoflow_desktop/src/renderer/App.tsx` - 渲染层主组件
- `echoflow_desktop/src/renderer/index.html` - CSP 配置

### Web 端
- `echoflow_web/src/pages/Download.tsx` - 下载页面
- `echoflow_web/nginx.conf` - Nginx 配置（`/downloads/` 路由）
- `docker-compose.yml` - 卷挂载配置

### 产物
- `downloads/` - 安装包输出目录
- `echoflow_desktop/dist/` - 构建中间产物

---

## 参考资料

- [Electron Builder 文档](https://www.electron.build/)
- [Apple 代码签名指南](https://developer.apple.com/support/code-signing/)
- [Windows 签名最佳实践](https://docs.microsoft.com/en-us/windows/win32/seccrypto/cryptography-tools)
