# 版本更新指南

## 发布新版本的完整流程

### 1. 修改版本号

#### 客户端版本号
编辑 `echoflow_desktop/package.json`：
```json
{
  "version": "1.0.1"  // 修改这里
}
```

#### 后端API版本号
编辑 `echoflow_backend/app/api/system.py`：
```python
LATEST_VERSION = "1.0.1"  # 修改这里

DOWNLOAD_URLS = {
    "mac_intel": "http://111.231.174.58/downloads/EchoFlow-1.0.1.dmg",
    "mac_arm": "http://111.231.174.58/downloads/EchoFlow-1.0.1-arm64.dmg",
    "windows": "http://111.231.174.58/downloads/EchoFlow-Setup-1.0.1.exe",
}

# 更新 release_notes
```

### 2. 打包新版本

```bash
cd echoflow_desktop
npm run dist:all  # 打包所有平台
```

生成的文件：
- `downloads/EchoFlow-1.0.1.dmg`
- `downloads/EchoFlow-1.0.1-arm64.dmg`
- `downloads/EchoFlow-Setup-1.0.1.exe`

### 3. 上传到服务器

#### 方式1: 通过Git LFS（推荐）
```bash
git add downloads/*.dmg downloads/*.exe
git commit -m "release: v1.0.1"
git push origin develop
```

#### 方式2: 直接上传到服务器
```bash
scp downloads/*.dmg root@111.231.174.58:/path/to/nginx/downloads/
scp downloads/*.exe root@111.231.174.58:/path/to/nginx/downloads/
```

### 4. 重启后端服务

```bash
ssh root@111.231.174.58
cd /path/to/EchoFlow
docker-compose restart backend
```

### 5. 验证更新机制

1. 打开旧版本客户端
2. 等待3秒后，应该看到顶部更新提示横幅
3. 点击"立即下载"，应该跳转到下载页面
4. 安装新版本并验证功能

---

## 版本号规范

使用[语义化版本](https://semver.org/lang/zh-CN/)：`主版本号.次版本号.修订号`

- **主版本号**：重大更新，可能不兼容旧版本（如 2.0.0）
- **次版本号**：新功能，向下兼容（如 1.1.0）
- **修订号**：Bug修复（如 1.0.1）

示例：
- `1.0.0` → `1.0.1`：修复bug
- `1.0.1` → `1.1.0`：新增功能
- `1.1.0` → `2.0.0`：重大架构变更

---

## 自动更新流程说明

### 客户端检查流程

1. **启动时检查**  
   客户端启动3秒后，自动请求 `GET /api/v1/version`

2. **版本比较**  
   将返回的 `version` 与本地 `package.json` 中的版本号比较

3. **显示提示**  
   如果服务端版本更新，显示顶部更新横幅

4. **用户操作**  
   - 点击"立即下载"：打开浏览器下载新版本
   - 点击"稍后提醒"：隐藏横幅（下次启动再提示）

### API返回格式

```json
{
  "version": "1.0.1",
  "downloads": {
    "mac_intel": "http://111.231.174.58/downloads/EchoFlow-1.0.1.dmg",
    "mac_arm": "http://111.231.174.58/downloads/EchoFlow-1.0.1-arm64.dmg",
    "windows": "http://111.231.174.58/downloads/EchoFlow-Setup-1.0.1.exe"
  },
  "release_notes": "修复了XXX问题，新增YYY功能",
  "release_date": "2026-01-25"
}
```

---

## 常见问题

### Q: 用户如何手动检查更新？
A: 目前仅支持启动时自动检查。后续可在设置页面添加"检查更新"按钮。

### Q: 是否支持强制更新？
A: 当前不支持。用户可以选择忽略更新继续使用旧版本。

### Q: 如何回退版本？
A: 从服务器下载旧版本安装包重新安装即可。用户数据不会丢失。

### Q: 配置文件会被覆盖吗？
A: 不会。用户配置存储在系统目录：
- macOS: `~/Library/Application Support/echoflow/`
- Windows: `%APPDATA%/echoflow/`
- Linux: `~/.config/echoflow/`

---

## 未来改进方向

1. **应用内自动下载**  
   使用 `electron-updater` 实现后台下载并安装

2. **增量更新**  
   只下载差异部分，减少流量消耗

3. **版本回滚**  
   支持一键回退到上一个稳定版本

4. **更新日志展示**  
   在应用内显示完整的版本更新历史
