import { useState, useEffect } from 'react'

interface Status {
  isRecording: boolean
  privacyMode: boolean
  isLoggedIn: boolean
}

interface Settings {
  apiBaseUrl: string
  captureInterval: number
  appBlacklist: string[]
  domainBlacklist: string[]
}

interface Capture {
  timestamp: Date
  thumbnail: string
  uploaded: boolean
}

function App() {
  const [status, setStatus] = useState<Status>({
    isRecording: false,
    privacyMode: false,
    isLoggedIn: false
  })
  const [recentCaptures, setRecentCaptures] = useState<Capture[]>([])
  const [showLogin, setShowLogin] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [loginError, setLoginError] = useState('')
  const [loginLoading, setLoginLoading] = useState(false)
  const [settings, setSettings] = useState<Settings>({
    apiBaseUrl: 'http://localhost:8000/api/v1',
    captureInterval: 5000,
    appBlacklist: [],
    domainBlacklist: []
  })

  useEffect(() => {
    loadStatus()
    loadSettings()
    const interval = setInterval(loadStatus, 3000)
    return () => clearInterval(interval)
  }, [])

  const loadStatus = async () => {
    const s = await window.electronAPI.getStatus()
    setStatus(s)
    
    if (s.isRecording) {
      const captures = await window.electronAPI.getRecentCaptures()
      setRecentCaptures(captures)
    }
  }

  const loadSettings = async () => {
    const s = await window.electronAPI.getSettings()
    setSettings(s)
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
        setLoginError('需要 OTP 验证，请使用 Web 端登录')
        setLoginLoading(false)
        return
      }
      
      await window.electronAPI.login({
        accessToken: data.tokens.access_token,
        refreshToken: data.tokens.refresh_token
      })
      
      setShowLogin(false)
      setLoginEmail('')
      setLoginPassword('')
      loadStatus()
    } catch (error: any) {
      setLoginError(error.message || '登录失败')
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

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleLogin()
    }
  }

  // 设置页面
  if (showSettings) {
    return (
      <div className="app">
        <div className="header">
          <button className="back-btn" onClick={() => setShowSettings(false)}>
            ← 返回
          </button>
          <h1>设置</h1>
        </div>

        <div className="settings-form">
          <div className="input-group">
            <label>API 服务器地址</label>
            <input
              type="text"
              value={settings.apiBaseUrl}
              onChange={(e) => setSettings({ ...settings, apiBaseUrl: e.target.value })}
              placeholder="http://localhost:8000/api/v1"
            />
          </div>

          <div className="input-group">
            <label>截图间隔 (毫秒)</label>
            <select
              value={settings.captureInterval}
              onChange={(e) => setSettings({ ...settings, captureInterval: parseInt(e.target.value) })}
            >
              <option value="3000">3 秒</option>
              <option value="5000">5 秒</option>
              <option value="10000">10 秒</option>
              <option value="30000">30 秒</option>
              <option value="60000">1 分钟</option>
            </select>
          </div>

          <button className="btn btn-primary" onClick={handleSaveSettings}>
            保存设置
          </button>
        </div>
      </div>
    )
  }

  // 登录页面
  if (!status.isLoggedIn) {
    return (
      <div className="app login-page">
        <div className="logo-section">
          <div className="logo">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .962 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.962 0z"/>
            </svg>
          </div>
          <h1>EchoFlow</h1>
          <p>智能记忆助手</p>
        </div>

        <div className="login-form">
          <div className="input-group">
            <label>邮箱</label>
            <input
              type="email"
              value={loginEmail}
              onChange={(e) => setLoginEmail(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="your@email.com"
              autoFocus
            />
          </div>
          <div className="input-group">
            <label>密码</label>
            <input
              type="password"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="••••••••"
            />
          </div>
          
          {loginError && <p className="error-text">{loginError}</p>}
          
          <button 
            className="btn btn-primary" 
            onClick={handleLogin}
            disabled={loginLoading}
          >
            {loginLoading ? '登录中...' : '登录'}
          </button>

          <button 
            className="btn btn-link"
            onClick={() => setShowSettings(true)}
          >
            ⚙️ 设置 API 地址
          </button>
        </div>
      </div>
    )
  }

  // 主界面
  return (
    <div className="app">
      <div className="header">
        <div className="logo-small">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .962 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.962 0z"/>
          </svg>
        </div>
        <span>EchoFlow</span>
        <button className="settings-btn" onClick={() => setShowSettings(true)}>
          ⚙️
        </button>
      </div>

      {/* 状态卡片 */}
      <div className="status-card">
        <div className={`status-indicator ${status.isRecording ? 'recording' : 'paused'}`}>
          <div className="pulse" />
          <span>{status.isRecording ? '正在录制' : '已暂停'}</span>
        </div>
        
        {status.privacyMode && (
          <div className="privacy-badge">
            🔒 隐私模式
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
                <rect x="6" y="6" width="12" height="12" rx="1"/>
              </svg>
              暂停
            </>
          ) : (
            <>
              <svg viewBox="0 0 24 24" fill="currentColor">
                <circle cx="12" cy="12" r="8"/>
              </svg>
              开始
            </>
          )}
        </button>

        <button 
          className={`control-btn privacy ${status.privacyMode ? 'active' : ''}`}
          onClick={handleTogglePrivacy}
        >
          {status.privacyMode ? '🔓 关闭隐私' : '🔒 隐私模式'}
        </button>
      </div>

      {/* 最近截图 */}
      {recentCaptures.length > 0 && (
        <div className="recent-section">
          <h3>最近截图</h3>
          <div className="captures-grid">
            {recentCaptures.slice(0, 4).map((capture, index) => (
              <div key={index} className="capture-item">
                <img src={capture.thumbnail} alt="" />
                <span className={`upload-status ${capture.uploaded ? 'uploaded' : 'pending'}`}>
                  {capture.uploaded ? '✓' : '⏳'}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 底部操作 */}
      <div className="footer">
        <button className="btn btn-link" onClick={handleLogout}>
          退出登录
        </button>
      </div>
    </div>
  )
}

export default App
