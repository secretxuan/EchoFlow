import { useState, useEffect } from 'react'
import './styles.css'

interface Status {
  isRecording: boolean
  privacyMode: boolean
  isLoggedIn: boolean
}

interface Settings {
  apiBaseUrl: string
  captureInterval: number
}

function App() {
  const [status, setStatus] = useState<Status>({
    isRecording: false,
    privacyMode: false,
    isLoggedIn: false
  })
  const [showSettings, setShowSettings] = useState(false)
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [loginError, setLoginError] = useState('')
  const [loginLoading, setLoginLoading] = useState(false)
  const [settings, setSettings] = useState<Settings>({
    apiBaseUrl: 'http://localhost/api/v1',
    captureInterval: 5000
  })
  const [captureCount, setCaptureCount] = useState(0)

  useEffect(() => {
    loadStatus()
    loadSettings()
    const interval = setInterval(() => {
      loadStatus()
      setCaptureCount(c => c + 1)
    }, 3000)
    return () => clearInterval(interval)
  }, [])

  const loadStatus = async () => {
    try {
      const s = await window.electronAPI.getStatus()
      setStatus(s)
    } catch (e) {
      console.error('Failed to load status:', e)
    }
  }

  const loadSettings = async () => {
    try {
      const s = await window.electronAPI.getSettings()
      setSettings(s)
    } catch (e) {
      console.error('Failed to load settings:', e)
    }
  }

  const handleToggleRecording = async () => {
    await window.electronAPI.toggleRecording()
    loadStatus()
  }

  const handleTogglePrivacy = async () => {
    await window.electronAPI.togglePrivacy()
    loadStatus()
  }

  const handleLogin = async () => {
    if (!loginEmail || !loginPassword) {
      setLoginError('请填写邮箱和密码')
      return
    }
    
    setLoginError('')
    setLoginLoading(true)
    
    try {
      const data = await window.electronAPI.apiLogin({
        email: loginEmail,
        password: loginPassword
      })
      
      if (data.requires_otp) {
        setLoginError('需要两步验证，请使用网页版登录')
        setLoginLoading(false)
        return
      }
      
      await window.electronAPI.login({
        accessToken: data.tokens.access_token,
        refreshToken: data.tokens.refresh_token
      })
      
      setLoginEmail('')
      setLoginPassword('')
      loadStatus()
    } catch (error: any) {
      setLoginError(error.message || '登录失败，请检查网络连接')
    } finally {
      setLoginLoading(false)
    }
  }

  const handleLogout = async () => {
    await window.electronAPI.logout()
    loadStatus()
  }

  const handleSaveSettings = async () => {
    await window.electronAPI.saveSettings(settings)
    setShowSettings(false)
  }

  const handleResetApiUrl = async () => {
    const defaultUrl = await window.electronAPI.resetApiUrl()
    setSettings({ ...settings, apiBaseUrl: defaultUrl })
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleLogin()
  }

  // 设置页面
  if (showSettings) {
    return (
      <div className="app">
        <div className="window-drag" />
        <div className="settings-page">
          <button className="back-button" onClick={() => setShowSettings(false)}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M19 12H5M12 19l-7-7 7-7"/>
            </svg>
            返回
          </button>
          
          <h1>设置</h1>
          
          <div className="settings-section">
            <label>API 服务器</label>
            <div className="input-row">
              <input
                type="text"
                value={settings.apiBaseUrl}
                onChange={(e) => setSettings({ ...settings, apiBaseUrl: e.target.value })}
                placeholder="http://localhost/api/v1"
              />
              <button className="reset-btn" onClick={handleResetApiUrl}>
                重置
              </button>
            </div>
            <p className="hint">Docker 部署后使用 http://localhost/api/v1</p>
          </div>

          <div className="settings-section">
            <label>截图间隔</label>
            <div className="radio-group">
              {[
                { value: 3000, label: '3 秒' },
                { value: 5000, label: '5 秒' },
                { value: 10000, label: '10 秒' },
                { value: 30000, label: '30 秒' },
              ].map(opt => (
                <button
                  key={opt.value}
                  className={`radio-btn ${settings.captureInterval === opt.value ? 'active' : ''}`}
                  onClick={() => setSettings({ ...settings, captureInterval: opt.value })}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <button className="primary-btn" onClick={handleSaveSettings}>
            保存设置
          </button>
        </div>
      </div>
    )
  }

  // 登录页面
  if (!status.isLoggedIn) {
    return (
      <div className="app">
        <div className="window-drag" />
        <div className="login-page">
          {/* 背景动画 */}
          <div className="bg-gradient" />
          <div className="bg-orb orb-1" />
          <div className="bg-orb orb-2" />
          
          <div className="login-content">
            {/* Logo */}
            <div className="logo-container">
              <div className="logo">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .962 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.962 0z"/>
                </svg>
              </div>
              <h1>EchoFlow</h1>
              <p>智能屏幕记录 · AI 日报生成</p>
            </div>
            
            {/* 登录表单 */}
            <div className="login-form">
              <div className="input-wrapper">
                <svg className="input-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
                  <polyline points="22,6 12,13 2,6"/>
                </svg>
                <input
                  type="email"
                  value={loginEmail}
                  onChange={(e) => setLoginEmail(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="邮箱地址"
                  autoFocus
                />
              </div>
              
              <div className="input-wrapper">
                <svg className="input-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                </svg>
                <input
                  type="password"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="密码"
                />
              </div>
              
              {loginError && (
                <div className="error-message">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="10"/>
                    <line x1="12" y1="8" x2="12" y2="12"/>
                    <line x1="12" y1="16" x2="12.01" y2="16"/>
                  </svg>
                  {loginError}
                </div>
              )}
              
              <button 
                className="login-btn" 
                onClick={handleLogin}
                disabled={loginLoading}
              >
                {loginLoading ? (
                  <div className="spinner" />
                ) : (
                  <>
                    登录
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <line x1="5" y1="12" x2="19" y2="12"/>
                      <polyline points="12 5 19 12 12 19"/>
                    </svg>
                  </>
                )}
              </button>
            </div>
            
            {/* 底部操作 */}
            <div className="login-footer">
              <button className="settings-link" onClick={() => setShowSettings(true)}>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="3"/>
                  <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
                </svg>
                服务器设置
              </button>
              <span className="api-hint">API: {settings.apiBaseUrl}</span>
            </div>
          </div>
        </div>
      </div>
    )
  }

  // 主界面
  return (
    <div className="app">
      <div className="window-drag" />
      <div className="main-page">
        {/* 头部 */}
        <header className="header">
          <div className="header-left">
            <div className="mini-logo">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .962 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.962 0z"/>
              </svg>
            </div>
            <span>EchoFlow</span>
          </div>
          <button className="icon-btn" onClick={() => setShowSettings(true)}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="3"/>
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
            </svg>
          </button>
        </header>

        {/* 状态卡片 */}
        <div className="status-card">
          <div className={`status-ring ${status.isRecording ? 'recording' : 'paused'}`}>
            <div className="ring-inner">
              {status.isRecording ? (
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <circle cx="12" cy="12" r="8"/>
                </svg>
              ) : (
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <rect x="6" y="6" width="12" height="12" rx="2"/>
                </svg>
              )}
            </div>
            {status.isRecording && <div className="ring-pulse" />}
          </div>
          <div className="status-text">
            <h2>{status.isRecording ? '正在录制' : '已暂停'}</h2>
            <p>{status.isRecording ? '屏幕活动记录中...' : '点击下方按钮开始'}</p>
          </div>
          {status.privacyMode && (
            <div className="privacy-badge">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
              </svg>
              隐私模式
            </div>
          )}
        </div>

        {/* 控制按钮 */}
        <div className="controls">
          <button 
            className={`control-btn ${status.isRecording ? 'stop' : 'start'}`}
            onClick={handleToggleRecording}
          >
            {status.isRecording ? (
              <>
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <rect x="6" y="6" width="12" height="12" rx="2"/>
                </svg>
                暂停录制
              </>
            ) : (
              <>
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <circle cx="12" cy="12" r="8"/>
                </svg>
                开始录制
              </>
            )}
          </button>

          <button 
            className={`control-btn secondary ${status.privacyMode ? 'active' : ''}`}
            onClick={handleTogglePrivacy}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
              <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
            </svg>
            {status.privacyMode ? '关闭隐私' : '隐私模式'}
          </button>
        </div>

        {/* 快捷操作 */}
        <div className="quick-actions">
          <button 
            className="action-btn"
            onClick={() => window.open('http://localhost', '_blank')}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
              <line x1="3" y1="9" x2="21" y2="9"/>
              <line x1="9" y1="21" x2="9" y2="9"/>
            </svg>
            打开面板
          </button>
          <button className="action-btn" onClick={handleLogout}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
              <polyline points="16 17 21 12 16 7"/>
              <line x1="21" y1="12" x2="9" y2="12"/>
            </svg>
            退出登录
          </button>
        </div>
      </div>
    </div>
  )
}

export default App
