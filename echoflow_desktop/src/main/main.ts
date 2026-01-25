/**
 * EchoFlow Desktop - Main Process
 * 负责系统托盘、窗口管理、截图调度
 */
import { app, BrowserWindow, Tray, Menu, nativeImage, ipcMain, screen, NativeImage } from 'electron'
import * as path from 'path'
import Store from 'electron-store'
import { CaptureService } from './services/capture'
import { UploadService } from './services/upload'
import { PrivacyService } from './services/privacy'
import { StoreSchema } from './services/types'

// 扩展 app 类型以支持 isQuitting
let isQuitting = false

// 配置存储
const store = new Store<StoreSchema>({
  defaults: {
    apiBaseUrl: 'http://localhost/api/v1',  // Docker 部署后通过 nginx 代理
    accessToken: '',
    refreshToken: '',
    captureInterval: 5000, // 5秒
    isRecording: false, // 默认不录制，需要用户手动开启
    privacyMode: false,
    appBlacklist: [],
    domainBlacklist: [],
    // LLM 配置
    llmApiKey: '',  // 用户自己的 API Key
    llmBaseUrl: '', // 用户自己的 API Base URL
    llmModel: '',   // 留空使用服务端默认
    visionModel: '', // 留空使用服务端默认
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
  // 获取屏幕尺寸，窗口居中显示
  const { width: screenWidth, height: screenHeight } = screen.getPrimaryDisplay().workAreaSize
  
  // 完整应用窗口尺寸
  const windowWidth = 1200
  const windowHeight = 800
  
  mainWindow = new BrowserWindow({
    width: windowWidth,
    height: windowHeight,
    minWidth: 900,
    minHeight: 600,
    x: Math.round((screenWidth - windowWidth) / 2),
    y: Math.round((screenHeight - windowHeight) / 2),
    show: true,
    frame: true,
    resizable: true, // 允许调整大小
    skipTaskbar: false,
    titleBarStyle: 'hiddenInset', // macOS 隐藏标题栏但保留控制按钮
    backgroundColor: '#0a0a0f',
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
    // 开发模式打开 DevTools
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else {
    mainWindow.loadFile(path.join(__dirname, '../renderer/index.html'))
  }

  // 窗口关闭时隐藏到托盘而不是退出
  mainWindow.on('close', (event) => {
    if (!isQuitting) {
      event.preventDefault()
      mainWindow?.hide()
    }
  })

  // 监听窗口隐藏事件，用于处理用户手动关闭窗口时的状态
  mainWindow.on('hide', () => {
    console.log('[Window] Window hidden, recording state:', store.get('isRecording'))
  })
}

// 创建托盘图标（动态生成）
function createTrayIcon(): NativeImage {
  // 创建一个 16x16 的简单图标
  const size = 16
  const canvas = Buffer.alloc(size * size * 4) // RGBA
  
  // 绘制一个紫色圆形图标
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const idx = (y * size + x) * 4
      const dx = x - size / 2
      const dy = y - size / 2
      const dist = Math.sqrt(dx * dx + dy * dy)
      
      if (dist < size / 2 - 1) {
        // 内部填充 - 紫色渐变
        canvas[idx] = 99      // R
        canvas[idx + 1] = 102 // G
        canvas[idx + 2] = 241 // B (primary color)
        canvas[idx + 3] = 255 // A
      } else if (dist < size / 2) {
        // 边缘抗锯齿
        const alpha = Math.max(0, 255 * (size / 2 - dist))
        canvas[idx] = 99
        canvas[idx + 1] = 102
        canvas[idx + 2] = 241
        canvas[idx + 3] = Math.round(alpha)
      } else {
        // 透明
        canvas[idx] = 0
        canvas[idx + 1] = 0
        canvas[idx + 2] = 0
        canvas[idx + 3] = 0
      }
    }
  }
  
  return nativeImage.createFromBuffer(canvas, { width: size, height: size })
}

// 创建系统托盘
function createTray() {
  const icon = createTrayIcon()
  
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
        require('electron').shell.openExternal('http://localhost')
      }
    },
    {
      label: '显示窗口',
      click: () => {
        mainWindow?.show()
        mainWindow?.focus()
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
      isLoggedIn: !!store.get('accessToken'),
      accessToken: store.get('accessToken') || ''  // 用于流式 API 调用
    }
  })

  // API 登录（通过主进程发起请求，避免 CORS）
  ipcMain.handle('api-login', async (_, { email, password }) => {
    const baseUrl = store.get('apiBaseUrl') || 'http://localhost/api/v1'
    const loginUrl = `${baseUrl}/auth/login`
    
    console.log('[API] Login attempt to:', loginUrl)
    
    try {
      const response = await fetch(loginUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      })
      
      console.log('[API] Response status:', response.status)
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ message: '登录失败' })) as { message?: string }
        throw new Error(errorData.message || `登录失败 (${response.status})`)
      }
      
      const data = await response.json()
      console.log('[API] Login successful')
      return data
    } catch (err) {
      const error = err as Error
      console.error('[API] Login error:', error.message)
      // 更友好的错误信息
      if (error.message.includes('fetch failed') || error.message.includes('ECONNREFUSED')) {
        throw new Error(`无法连接服务器 (${baseUrl})，请检查：\n1. Docker 服务是否运行\n2. API 地址是否正确`)
      }
      throw new Error(error.message || '网络错误')
    }
  })
  
  // 获取设置
  ipcMain.handle('get-settings', () => {
    return {
      apiBaseUrl: store.get('apiBaseUrl'),
      captureInterval: store.get('captureInterval'),
      appBlacklist: store.get('appBlacklist'),
      domainBlacklist: store.get('domainBlacklist'),
      llmApiKey: store.get('llmApiKey') || '',
      llmBaseUrl: store.get('llmBaseUrl') || '',
      llmModel: store.get('llmModel') || '',
      visionModel: store.get('visionModel') || ''
    }
  })
  
  // 重置 API 地址为默认值
  ipcMain.handle('reset-api-url', () => {
    const defaultUrl = 'http://localhost/api/v1'
    store.set('apiBaseUrl', defaultUrl)
    console.log('[Settings] Reset API URL to:', defaultUrl)
    return defaultUrl
  })
  
  // 保存设置
  ipcMain.handle('save-settings', (_, settings) => {
    if (settings.apiBaseUrl) store.set('apiBaseUrl', settings.apiBaseUrl)
    if (settings.captureInterval) store.set('captureInterval', settings.captureInterval)
    if (settings.appBlacklist) store.set('appBlacklist', settings.appBlacklist)
    if (settings.domainBlacklist) store.set('domainBlacklist', settings.domainBlacklist)
    // 保存 LLM 配置（允许设置为空字符串表示使用默认）
    if (settings.llmApiKey !== undefined) store.set('llmApiKey', settings.llmApiKey)
    if (settings.llmBaseUrl !== undefined) store.set('llmBaseUrl', settings.llmBaseUrl)
    if (settings.llmModel !== undefined) store.set('llmModel', settings.llmModel)
    if (settings.visionModel !== undefined) store.set('visionModel', settings.visionModel)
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
  
  // 注册账号
  ipcMain.handle('api-register', async (_, { email, password, nickname }) => {
    const baseUrl = store.get('apiBaseUrl') || 'http://localhost/api/v1'
    const registerUrl = `${baseUrl}/auth/register`
    
    console.log('[API] Register attempt to:', registerUrl)
    
    try {
      const response = await fetch(registerUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, nickname })
      })
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ message: '注册失败' })) as { message?: string }
        throw new Error(errorData.message || `注册失败 (${response.status})`)
      }
      
      const data = await response.json()
      console.log('[API] Register successful')
      return data
    } catch (err) {
      const error = err as Error
      console.error('[API] Register error:', error.message)
      throw new Error(error.message || '网络错误')
    }
  })
  
  // 流式 API 请求 (SSE)
  ipcMain.handle('api-stream-request', async (event, { method, endpoint, body }) => {
    const baseUrl = store.get('apiBaseUrl') || 'http://localhost/api/v1'
    const accessToken = store.get('accessToken')
    const url = `${baseUrl}${endpoint}`
    
    console.log(`[API Stream] ${method} ${url}`)
    
    try {
      const response = await fetch(url, {
        method,
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'text/event-stream',
          ...(accessToken ? { 'Authorization': `Bearer ${accessToken}` } : {})
        },
        ...(body ? { body: JSON.stringify(body) } : {})
      })
      
      if (!response.ok) {
        const errorText = await response.text()
        console.error('[API Stream] Error:', response.status, errorText)
        event.sender.send('api-stream-event', { type: 'error', message: `请求失败 (${response.status})` })
        return
      }
      
      if (!response.body) {
        event.sender.send('api-stream-event', { type: 'error', message: '无法读取响应流' })
        return
      }
      
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6))
              console.log('[API Stream] Event:', data.type, data.stage || '', data.message || '')
              event.sender.send('api-stream-event', data)
            } catch (e) {
              console.warn('[API Stream] Failed to parse:', line)
            }
          }
        }
      }
      
      // 处理剩余的缓冲数据
      if (buffer.startsWith('data: ')) {
        try {
          const data = JSON.parse(buffer.slice(6))
          event.sender.send('api-stream-event', data)
        } catch (e) {
          // ignore
        }
      }
      
      console.log('[API Stream] Completed')
    } catch (err) {
      const error = err as Error
      console.error('[API Stream] Error:', error.message)
      event.sender.send('api-stream-event', { type: 'error', message: error.message || '网络错误' })
    }
  })
  
  // 通用 API 请求
  ipcMain.handle('api-request', async (_, { method, endpoint, body }) => {
    const baseUrl = store.get('apiBaseUrl') || 'http://localhost/api/v1'
    const accessToken = store.get('accessToken')
    const url = `${baseUrl}${endpoint}`
    
    console.log(`[API] ${method} ${url}`, body ? JSON.stringify(body).substring(0, 200) : '')
    
    try {
      const startTime = Date.now()
      const response = await fetch(url, {
        method,
        headers: {
          'Content-Type': 'application/json',
          ...(accessToken ? { 'Authorization': `Bearer ${accessToken}` } : {})
        },
        ...(body ? { body: JSON.stringify(body) } : {})
      })
      
      const elapsed = Date.now() - startTime
      console.log(`[API] Response: ${response.status} (${elapsed}ms)`)
      
      // Token 过期，尝试刷新
      if (response.status === 401) {
        console.log('[API] Token expired, attempting refresh...')
        const refreshToken = store.get('refreshToken')
        if (refreshToken) {
          const refreshResponse = await fetch(`${baseUrl}/auth/refresh`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: refreshToken })
          })
          
          if (refreshResponse.ok) {
            const tokens = await refreshResponse.json() as { access_token: string; refresh_token: string }
            store.set('accessToken', tokens.access_token)
            store.set('refreshToken', tokens.refresh_token)
            console.log('[API] Token refreshed, retrying request...')
            
            // 重试原始请求
            const retryResponse = await fetch(url, {
              method,
              headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${tokens.access_token}`
              },
              ...(body ? { body: JSON.stringify(body) } : {})
            })
            
            if (!retryResponse.ok) {
              const errorText = await retryResponse.text()
              console.error('[API] Retry failed:', retryResponse.status, errorText.substring(0, 200))
              throw new Error(`请求失败 (${retryResponse.status})`)
            }
            const retryData = await retryResponse.json()
            console.log('[API] Retry successful')
            return retryData
          } else {
            // 刷新失败，需要重新登录
            console.log('[API] Token refresh failed, session expired')
            store.set('accessToken', '')
            store.set('refreshToken', '')
            throw new Error('SESSION_EXPIRED')
          }
        }
        throw new Error('SESSION_EXPIRED')
      }
      
      if (!response.ok) {
        const errorText = await response.text()
        console.error('[API] Error response:', response.status, errorText.substring(0, 500))
        
        let errorMessage = `请求失败 (${response.status})`
        try {
          const errorData = JSON.parse(errorText) as { message?: string; detail?: string }
          errorMessage = errorData.message || errorData.detail || errorMessage
        } catch {
          // 无法解析JSON，使用默认错误信息
        }
        throw new Error(errorMessage)
      }
      
      // 检查是否有内容返回
      const text = await response.text()
      if (!text) {
        console.log('[API] Empty response')
        return null
      }
      
      const data = JSON.parse(text)
      console.log('[API] Success, data keys:', Object.keys(data).join(', '))
      return data
    } catch (err) {
      const error = err as Error
      console.error('[API] Request error:', error.message)
      
      // 提供更友好的错误信息
      if (error.message.includes('fetch failed') || error.message.includes('ECONNREFUSED')) {
        throw new Error(`无法连接服务器 (${baseUrl})`)
      }
      throw error
    }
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
  // 关闭最后一个窗口时自动暂停录制，避免后台无感继续
  if (store.get('isRecording')) {
    store.set('isRecording', false)
    captureService?.stop()
    updateTrayMenu()
  }
})

// 应用退出前清理
app.on('before-quit', () => {
  isQuitting = true
  // 确保彻底停止录制并清除自动恢复标记
  if (store.get('isRecording')) {
    store.set('isRecording', false)
  }
  captureService?.stop()
})

// 兜底: quit 事件也清理
app.on('quit', () => {
  if (store.get('isRecording')) {
    store.set('isRecording', false)
  }
  captureService?.stop()
})

