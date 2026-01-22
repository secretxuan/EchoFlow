/**
 * EchoFlow Desktop - Main Process
 * 负责系统托盘、窗口管理、截图调度
 */
import { app, BrowserWindow, Tray, Menu, nativeImage, ipcMain, screen } from 'electron'
import * as path from 'path'
import Store from 'electron-store'
import { CaptureService } from './services/capture'
import { UploadService } from './services/upload'
import { PrivacyService } from './services/privacy'
import { StoreSchema } from './services/types'

// 配置存储
const store = new Store<StoreSchema>({
  defaults: {
    apiBaseUrl: 'http://localhost:8000/api/v1',
    accessToken: '',
    refreshToken: '',
    captureInterval: 5000, // 5秒
    isRecording: true,
    privacyMode: false,
    appBlacklist: [],
    domainBlacklist: [],
  }
})

// 全局变量
let mainWindow: BrowserWindow | null = null
let tray: Tray | null = null
let captureService: CaptureService | null = null
let uploadService: UploadService | null = null
let privacyService: PrivacyService | null = null

// 创建主窗口
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 400,
    height: 500,
    show: false,
    frame: false,
    resizable: false,
    skipTaskbar: true,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    }
  })

  // 开发模式加载 vite 服务器，生产模式加载打包文件
  const isDev = !app.isPackaged
  
  if (isDev) {
    // 开发模式：尝试连接 Vite 开发服务器
    const devUrl = process.env.VITE_DEV_SERVER_URL || 'http://localhost:5173'
    mainWindow.loadURL(devUrl).catch(() => {
      // 如果 Vite 服务器未运行，尝试加载本地文件
      const localFile = path.join(__dirname, '../renderer/index.html')
      mainWindow?.loadFile(localFile).catch(console.error)
    })
  } else {
    mainWindow.loadFile(path.join(__dirname, '../renderer/index.html'))
  }

  // 点击外部关闭窗口
  mainWindow.on('blur', () => {
    mainWindow?.hide()
  })
}

// 创建系统托盘
function createTray() {
  // 创建托盘图标
  const iconPath = path.join(__dirname, '../../assets/tray-icon.png')
  const icon = nativeImage.createFromPath(iconPath).resize({ width: 16, height: 16 })
  
  tray = new Tray(icon)
  tray.setToolTip('EchoFlow - 智能记忆助手')
  
  updateTrayMenu()
  
  // 点击托盘图标显示窗口
  tray.on('click', () => {
    if (mainWindow) {
      if (mainWindow.isVisible()) {
        mainWindow.hide()
      } else {
        // 在托盘图标旁边显示窗口
        const trayBounds = tray!.getBounds()
        const windowBounds = mainWindow.getBounds()
        
        const x = Math.round(trayBounds.x + trayBounds.width / 2 - windowBounds.width / 2)
        const y = Math.round(trayBounds.y + trayBounds.height)
        
        mainWindow.setPosition(x, y)
        mainWindow.show()
      }
    }
  })
}

// 更新托盘菜单
function updateTrayMenu() {
  const isRecording = store.get('isRecording') as boolean
  const privacyMode = store.get('privacyMode') as boolean
  
  const contextMenu = Menu.buildFromTemplate([
    {
      label: isRecording ? '✅ 正在录制' : '⏸️ 已暂停',
      enabled: false
    },
    { type: 'separator' },
    {
      label: isRecording ? '暂停录制' : '继续录制',
      click: () => toggleRecording()
    },
    {
      label: privacyMode ? '🔒 隐私模式 (开启)' : '🔓 隐私模式 (关闭)',
      click: () => togglePrivacyMode()
    },
    { type: 'separator' },
    {
      label: '设置',
      click: () => {
        if (mainWindow) {
          mainWindow.show()
        }
      }
    },
    {
      label: '打开 Web 面板',
      click: () => {
        require('electron').shell.openExternal('http://localhost:5173')
      }
    },
    { type: 'separator' },
    {
      label: '退出',
      click: () => app.quit()
    }
  ])
  
  tray?.setContextMenu(contextMenu)
  
  // 更新图标颜色
  // TODO: 根据状态更改图标
}

// 切换录制状态
function toggleRecording() {
  const current = store.get('isRecording') as boolean
  store.set('isRecording', !current)
  
  if (!current) {
    captureService?.start()
  } else {
    captureService?.stop()
  }
  
  updateTrayMenu()
}

// 切换隐私模式
function togglePrivacyMode() {
  const current = store.get('privacyMode') as boolean
  store.set('privacyMode', !current)
  
  if (!current) {
    // 开启隐私模式，暂停录制 15 分钟
    captureService?.stop()
    setTimeout(() => {
      if (store.get('privacyMode')) {
        store.set('privacyMode', false)
        if (store.get('isRecording')) {
          captureService?.start()
        }
        updateTrayMenu()
      }
    }, 15 * 60 * 1000) // 15 分钟后自动关闭
  } else {
    // 关闭隐私模式
    if (store.get('isRecording')) {
      captureService?.start()
    }
  }
  
  updateTrayMenu()
}

// 初始化服务
async function initServices() {
  uploadService = new UploadService(store)
  privacyService = new PrivacyService(store)
  captureService = new CaptureService(store, uploadService, privacyService)
  
  // 如果设置为录制，启动捕获服务
  if (store.get('isRecording')) {
    captureService.start()
  }
}

// IPC 通信
function setupIPC() {
  // 获取状态
  ipcMain.handle('get-status', () => {
    return {
      isRecording: store.get('isRecording'),
      privacyMode: store.get('privacyMode'),
      isLoggedIn: !!store.get('accessToken')
    }
  })

  // API 登录（通过主进程发起请求，避免 CORS）
  ipcMain.handle('api-login', async (_, { email, password }) => {
    const baseUrl = store.get('apiBaseUrl')
    try {
      const response = await fetch(`${baseUrl}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      })
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ message: '登录失败' })) as { message?: string }
        throw new Error(errorData.message || '登录失败')
      }
      
      return await response.json()
    } catch (err) {
      const error = err as Error
      throw new Error(error.message || '网络错误')
    }
  })
  
  // 获取设置
  ipcMain.handle('get-settings', () => {
    return {
      apiBaseUrl: store.get('apiBaseUrl'),
      captureInterval: store.get('captureInterval'),
      appBlacklist: store.get('appBlacklist'),
      domainBlacklist: store.get('domainBlacklist')
    }
  })
  
  // 保存设置
  ipcMain.handle('save-settings', (_, settings) => {
    if (settings.apiBaseUrl) store.set('apiBaseUrl', settings.apiBaseUrl)
    if (settings.captureInterval) store.set('captureInterval', settings.captureInterval)
    if (settings.appBlacklist) store.set('appBlacklist', settings.appBlacklist)
    if (settings.domainBlacklist) store.set('domainBlacklist', settings.domainBlacklist)
    return true
  })
  
  // 登录
  ipcMain.handle('login', (_, tokens) => {
    store.set('accessToken', tokens.accessToken)
    store.set('refreshToken', tokens.refreshToken)
    return true
  })
  
  // 登出
  ipcMain.handle('logout', () => {
    store.set('accessToken', '')
    store.set('refreshToken', '')
    return true
  })
  
  // 切换录制
  ipcMain.handle('toggle-recording', () => {
    toggleRecording()
    return store.get('isRecording')
  })
  
  // 切换隐私模式
  ipcMain.handle('toggle-privacy', () => {
    togglePrivacyMode()
    return store.get('privacyMode')
  })
  
  // 获取最近截图
  ipcMain.handle('get-recent-captures', () => {
    return captureService?.getRecentCaptures() || []
  })
}

// 应用准备就绪
app.whenReady().then(async () => {
  createWindow()
  createTray()
  setupIPC()
  await initServices()
  
  // macOS: 点击 dock 图标时重新创建窗口
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

// 所有窗口关闭时
app.on('window-all-closed', () => {
  // macOS 上保持应用运行
  if (process.platform !== 'darwin') {
    // Windows/Linux 上也保持运行（托盘应用）
    // app.quit()
  }
})

// 应用退出前清理
app.on('before-quit', () => {
  captureService?.stop()
})

