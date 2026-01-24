# EchoFlow 客户端下载目录

本目录存放桌面客户端的安装包，通过 Web 前端的 `/download` 页面提供下载。

## 当前版本：v1.0.0

### 可用安装包

| 平台 | 文件名 | 大小 | 说明 |
|------|--------|------|------|
| macOS Intel | `EchoFlow-1.0.0.dmg` | ~117MB | macOS 10.13+ (x64) |
| macOS Apple Silicon | `EchoFlow-1.0.0-arm64.dmg` | ~112MB | M1/M2/M3 芯片 Mac |
| Windows | `EchoFlow-Setup-1.0.0.exe` | ~95MB | Windows 10+ (x64) |

## 部署说明

### 1. 本地打包流程
```bash
cd echoflow_desktop
npm run dist:all  # 自动构建 + 打包所有平台 + 清理临时文件
```

或分步执行：
```bash
npm run build          # 1. 构建 TypeScript + React
npm run dist:mac       # 2. 打包 macOS (x64 + arm64)
npm run dist:win       # 3. 打包 Windows (x64)
npm run postbuild      # 4. 重命名文件 + 清理中间产物
```

### 2. Docker 部署自动映射

`docker-compose.yml` 已配置卷挂载：
```yaml
frontend:
  volumes:
    - ./downloads:/usr/share/nginx/downloads:ro
```

Nginx 配置（`echoflow_web/nginx.conf`）：
```nginx
location /downloads/ {
    alias /usr/share/nginx/downloads/;
    add_header Content-Disposition 'attachment';
}
```

### 3. 访问验证

启动服务后访问：
- **Web 下载页**：`http://your-server/download`
- **直接下载**：`http://your-server/downloads/EchoFlow-1.0.0.dmg`

## 文件命名规范

必须严格遵守以下命名（Web 端硬编码）：
- `EchoFlow-${version}.dmg` (macOS Intel)
- `EchoFlow-${version}-arm64.dmg` (macOS ARM)
- `EchoFlow-Setup-${version}.exe` (Windows)

当前版本从 `echoflow_desktop/package.json` 的 `version` 字段读取。

## 更新版本流程

1. 修改 `echoflow_desktop/package.json` 中的 `version`
2. 同步更新 `echoflow_web/src/pages/Download.tsx` 中的 `APP_VERSION`
3. 重新打包：`npm run dist:all`
4. 提交更新到 Git
5. 重启前端容器（或重新部署）

## 注意事项

- ⚠️ 本目录文件较大（~300MB），不应提交到 Git 仓库
- ⚠️ 已在 `.gitignore` 中排除 `downloads/*.{dmg,exe,AppImage,deb,zip}`
- ✅ Docker 挂载使用只读模式（`:ro`），防止容器内误修改
- ✅ 签名：macOS/Windows 安装包未签名，用户首次打开需手动授权（正式发布建议购买证书）

## GitHub Release 分发（推荐）

作为备选方案，可将安装包上传到 GitHub Release：

```bash
# 1. 创建并推送 tag
git tag v1.0.0
git push origin v1.0.0

# 2. 在 GitHub 仓库创建 Release，上传 downloads/*.{dmg,exe}

# 3. Web 端可改为跳转 GitHub Release 链接
```
