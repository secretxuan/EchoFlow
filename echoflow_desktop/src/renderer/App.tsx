import { useState, useEffect } from 'react'

interface Status {
  isRecording: boolean
  privacyMode: boolean
  isLoggedIn: boolean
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
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [loginError, setLoginError] = useState('')

  useEffect(() => {
    loadStatus()
    const interval = setInterval(loadStatus, 5000)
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

  const handleToggleRecording = async () => {
    await window.electronAPI.toggleRecording()
    loadStatus()
  }

  const handleTogglePrivacy = async () => {
    await window.electronAPI.togglePrivacy()
    loadStatus()
  }

  const handleLogin = async () => {
    setLoginError('')
    try {
      // 这里应该调用实际的 API
      // 简化版：直接保存 token
      const response = await fetch('http://localhost:8000/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: loginEmail, password: loginPassword })
      })
      
      if (!response.ok) {
        throw new Error('登录失败')
      }
      
      const data = await response.json()
      
      if (data.requires_otp) {
        setLoginError('需要 OTP 验证，请使用 Web 端登录')
        return
      }
      
      await window.electronAPI.login({
        accessToken: data.tokens.access_token,
        refreshToken: data.tokens.refresh_token
      })
      
      setShowLogin(false)
      loadStatus()
    } catch (error: any) {
      setLoginError(error.message || '登录失败')
    }
  }

  const handleLogout = async () => {
    await window.electronAPI.logout()
    loadStatus()
  }

  if (showLogin || !status.isLoggedIn) {
    return (
      <div className="container">
        <div className="header">
          <div className="logo">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z" />
              <path d="M2 17l10 5 10-5" />
              <path d="M2 12l10 5 10-5" />
            </svg>
          </div>
          <span className="title">EchoFlow</span>
        </div>

        <div className="login-form">
          <div className="input-group">
            <label>邮箱</label>
            <input
              type="email"
              value={loginEmail}
              onChange={(e) => setLoginEmail(e.target.value)}
              placeholder="your@email.com"
            />
          </div>
          <div className="input-group">
            <label>密码</label>
            <input
              type="password"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          {loginError && <p className="error-text">{loginError}</p>}
          <button className="btn btn-primary" onClick={handleLogin}>
            登录
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="container">
      <div className="header">
        <div className="logo">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 2L2 7l10 5 10-5-10-5z" />
            <path d="M2 17l10 5 10-5" />
            <path d="M2 12l10 5 10-5" />
          </svg>
        </div>
        <span className="title">EchoFlow</span>
      </div>

      <div className="status-card">
        <div className="status-row">
          <span className="status-label">录制状态</span>
          <span className="status-value">
            <span className={`status-dot ${status.isRecording ? 'active' : 'inactive'}`} />
            {status.isRecording ? '录制中' : '已暂停'}
          </span>
        </div>
        <div className="status-row">
          <span className="status-label">隐私模式</span>
          <span className="status-value">
            {status.privacyMode ? '🔒 开启' : '🔓 关闭'}
          </span>
        </div>
      </div>

      <button 
        className={`btn ${status.isRecording ? 'btn-secondary' : 'btn-primary'}`}
        onClick={handleToggleRecording}
      >
        {status.isRecording ? '暂停录制' : '开始录制'}
      </button>

      <button 
        className={`btn ${status.privacyMode ? 'btn-danger' : 'btn-secondary'}`}
        onClick={handleTogglePrivacy}
      >
        {status.privacyMode ? '关闭隐私模式' : '开启隐私模式 (15分钟)'}
      </button>

      <button className="btn btn-secondary" onClick={handleLogout}>
        退出登录
      </button>

      {recentCaptures.length > 0 && (
        <div className="recent-captures">
          <h3>最近截图</h3>
          <div className="captures-grid">
            {recentCaptures.slice(0, 6).map((capture, index) => (
              <div key={index} className="capture-thumb">
                <img src={capture.thumbnail} alt="" />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default App

