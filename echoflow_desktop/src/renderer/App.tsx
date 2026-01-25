import { useState, useEffect, useCallback, useRef } from 'react'
import './styles.css'

// ===== 类型定义 =====
interface Status {
  isRecording: boolean
  privacyMode: boolean
  isLoggedIn: boolean
  accessToken?: string
}

interface Settings {
  apiBaseUrl: string
  captureInterval: number
  llmApiKey: string
  llmBaseUrl: string
  llmModel: string
  visionModel: string
}

interface TimelineFrame {
  id: string
  time: string
  img_url: string
  thumbnail_url?: string
  context?: string
  activity_type?: string
}

interface SearchResult {
  id: string
  timestamp: string
  screenshot_url: string
  thumbnail_url?: string
  similarity: number
  window_title?: string
  app_name?: string
  ocr_summary?: string
}

interface Report {
  id: string
  report_date: string
  status: string
  content?: string
}

interface DailySummary {
  total_captures: number
  active_hours: number
  top_apps: { app: string; app_name?: string; duration: number }[]
}

// ===== 页面类型 =====
type Page = 'home' | 'timeline' | 'search' | 'reports' | 'settings'

// ===== 图标组件 =====
const Icons = {
  Home: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>
      <polyline points="9 22 9 12 15 12 15 22"/>
    </svg>
  ),
  Timeline: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="12" cy="12" r="10"/>
      <polyline points="12 6 12 12 16 14"/>
    </svg>
  ),
  Search: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="11" cy="11" r="8"/>
      <line x1="21" y1="21" x2="16.65" y2="16.65"/>
    </svg>
  ),
  Report: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
      <polyline points="14 2 14 8 20 8"/>
      <line x1="16" y1="13" x2="8" y2="13"/>
      <line x1="16" y1="17" x2="8" y2="17"/>
    </svg>
  ),
  Settings: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="12" cy="12" r="3"/>
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
    </svg>
  ),
  Record: () => (
    <svg viewBox="0 0 24 24" fill="currentColor">
      <circle cx="12" cy="12" r="8"/>
    </svg>
  ),
  Stop: () => (
    <svg viewBox="0 0 24 24" fill="currentColor">
      <rect x="6" y="6" width="12" height="12" rx="2"/>
    </svg>
  ),
  Shield: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
    </svg>
  ),
  Logout: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
      <polyline points="16 17 21 12 16 7"/>
      <line x1="21" y1="12" x2="9" y2="12"/>
    </svg>
  ),
  Star: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .962 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.962 0z"/>
    </svg>
  ),
  ChevronLeft: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polyline points="15 18 9 12 15 6"/>
    </svg>
  ),
  ChevronRight: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polyline points="9 18 15 12 9 6"/>
    </svg>
  ),
  Send: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <line x1="22" y1="2" x2="11" y2="13"/>
      <polygon points="22 2 15 22 11 13 2 9 22 2"/>
    </svg>
  ),
  Calendar: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>
      <line x1="16" y1="2" x2="16" y2="6"/>
      <line x1="8" y1="2" x2="8" y2="6"/>
      <line x1="3" y1="10" x2="21" y2="10"/>
    </svg>
  ),
  Play: () => (
    <svg viewBox="0 0 24 24" fill="currentColor">
      <polygon points="5 3 19 12 5 21 5 3"/>
    </svg>
  ),
  Pause: () => (
    <svg viewBox="0 0 24 24" fill="currentColor">
      <rect x="6" y="4" width="4" height="16"/>
      <rect x="14" y="4" width="4" height="16"/>
    </svg>
  ),
  ZoomIn: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="11" cy="11" r="8"/>
      <line x1="21" y1="21" x2="16.65" y2="16.65"/>
      <line x1="11" y1="8" x2="11" y2="14"/>
      <line x1="8" y1="11" x2="14" y2="11"/>
    </svg>
  ),
  User: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
      <circle cx="12" cy="7" r="4"/>
    </svg>
  ),
  Mail: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
      <polyline points="22,6 12,13 2,6"/>
    </svg>
  ),
  Lock: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
      <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
    </svg>
  ),
  Alert: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="12" cy="12" r="10"/>
      <line x1="12" y1="8" x2="12" y2="12"/>
      <line x1="12" y1="16" x2="12.01" y2="16"/>
    </svg>
  ),
  Check: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polyline points="20 6 9 17 4 12"/>
    </svg>
  ),
  Trash: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polyline points="3 6 5 6 21 6"/>
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
    </svg>
  ),
  Download: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
      <polyline points="7 10 12 15 17 10"/>
      <line x1="12" y1="15" x2="12" y2="3"/>
    </svg>
  ),
  Sparkles: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M12 3l1.5 4.5L18 9l-4.5 1.5L12 15l-1.5-4.5L6 9l4.5-1.5L12 3z"/>
      <path d="M5 19l.5 1.5L7 21l-1.5.5L5 23l-.5-1.5L3 21l1.5-.5L5 19z"/>
      <path d="M19 5l.5 1.5L21 7l-1.5.5L19 9l-.5-1.5L17 7l1.5-.5L19 5z"/>
    </svg>
  ),
  Eye: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
      <circle cx="12" cy="12" r="3"/>
    </svg>
  ),
  EyeOff: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/>
      <line x1="1" y1="1" x2="23" y2="23"/>
    </svg>
  ),
  Plus: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <line x1="12" y1="5" x2="12" y2="19"/>
      <line x1="5" y1="12" x2="19" y2="12"/>
    </svg>
  ),
  MessageSquare: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
    </svg>
  ),
  Image: () => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
      <circle cx="8.5" cy="8.5" r="1.5"/>
      <polyline points="21 15 16 10 5 21"/>
    </svg>
  ),
}

// ===== 主应用组件 =====
function App() {
  const [status, setStatus] = useState<Status>({ isRecording: false, privacyMode: false, isLoggedIn: false })
  const [currentPage, setCurrentPage] = useState<Page>('home')
  const [settings, setSettings] = useState<Settings>({ apiBaseUrl: 'http://localhost/api/v1', captureInterval: 5000, llmApiKey: '', llmBaseUrl: '', llmModel: '', visionModel: '' })
  
  // 登录状态
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [loginEmail, setLoginEmail] = useState('')
  const [loginPassword, setLoginPassword] = useState('')
  const [registerNickname, setRegisterNickname] = useState('')
  const [authError, setAuthError] = useState('')
  const [authLoading, setAuthLoading] = useState(false)

  useEffect(() => {
    loadStatus()
    loadSettings()
    const interval = setInterval(loadStatus, 5000)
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

  const handleLogin = async () => {
    if (!loginEmail || !loginPassword) {
      setAuthError('请填写邮箱和密码')
      return
    }
    setAuthError('')
    setAuthLoading(true)
    try {
      const data = await window.electronAPI.apiLogin({ email: loginEmail, password: loginPassword })
      if (data.requires_otp) {
        setAuthError('需要两步验证，请使用网页版登录')
        return
      }
      await window.electronAPI.login({ accessToken: data.tokens.access_token, refreshToken: data.tokens.refresh_token })
      setLoginEmail('')
      setLoginPassword('')
      loadStatus()
    } catch (error: any) {
      setAuthError(error.message || '登录失败')
    } finally {
      setAuthLoading(false)
    }
  }

  const handleRegister = async () => {
    if (!loginEmail || !loginPassword) {
      setAuthError('请填写邮箱和密码')
      return
    }
    setAuthError('')
    setAuthLoading(true)
    try {
      await window.electronAPI.apiRegister({ email: loginEmail, password: loginPassword, nickname: registerNickname || undefined })
      // 注册成功后自动登录
      const data = await window.electronAPI.apiLogin({ email: loginEmail, password: loginPassword })
      await window.electronAPI.login({ accessToken: data.tokens.access_token, refreshToken: data.tokens.refresh_token })
      setLoginEmail('')
      setLoginPassword('')
      setRegisterNickname('')
      loadStatus()
    } catch (error: any) {
      setAuthError(error.message || '注册失败')
    } finally {
      setAuthLoading(false)
    }
  }

  const handleLogout = async () => {
    await window.electronAPI.logout()
    loadStatus()
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      authMode === 'login' ? handleLogin() : handleRegister()
    }
  }

  // ===== 登录/注册页面 =====
  if (!status.isLoggedIn) {
    return (
      <div className="auth-page">
        <div className="auth-bg">
          <div className="auth-orb orb-1" />
          <div className="auth-orb orb-2" />
          <div className="auth-orb orb-3" />
        </div>
        
        <div className="auth-container">
          <div className="auth-logo">
            <div className="logo-icon">
              <Icons.Star />
            </div>
            <h1>EchoFlow</h1>
            <p>智能屏幕记录 · AI 日报生成</p>
          </div>

          <div className="auth-tabs">
            <button className={`auth-tab ${authMode === 'login' ? 'active' : ''}`} onClick={() => { setAuthMode('login'); setAuthError('') }}>
              登录
            </button>
            <button className={`auth-tab ${authMode === 'register' ? 'active' : ''}`} onClick={() => { setAuthMode('register'); setAuthError('') }}>
              注册
            </button>
          </div>

          <div className="auth-form">
            {authMode === 'register' && (
              <div className="input-group">
                <Icons.User />
                <input
                  type="text"
                  value={registerNickname}
                  onChange={(e) => setRegisterNickname(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="昵称（选填）"
                />
              </div>
            )}
            <div className="input-group">
              <Icons.Mail />
              <input
                type="email"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="邮箱地址"
                autoFocus
              />
            </div>
            <div className="input-group">
              <Icons.Lock />
              <input
                type="password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="密码"
              />
            </div>

            {authError && (
              <div className="auth-error">
                <Icons.Alert />
                {authError}
              </div>
            )}

            <button className="auth-submit" onClick={authMode === 'login' ? handleLogin : handleRegister} disabled={authLoading}>
              {authLoading ? <div className="spinner" /> : authMode === 'login' ? '登录' : '创建账号'}
            </button>
          </div>

          <div className="auth-footer">
            <p className="auth-hint">登录后开始智能记录你的屏幕活动</p>
          </div>
        </div>
      </div>
    )
  }

  // ===== 主应用界面 =====
  return (
    <>
      <div className="window-drag-bar" />
      <div className="app-container">
        {/* 侧边栏 */}
        <aside className="sidebar">
        <div className="sidebar-logo">
          <Icons.Star />
          <span>EchoFlow</span>
        </div>

        <nav className="sidebar-nav">
          <NavItem icon={<Icons.Home />} label="首页" active={currentPage === 'home'} onClick={() => setCurrentPage('home')} />
          <NavItem icon={<Icons.Timeline />} label="时间轴" active={currentPage === 'timeline'} onClick={() => setCurrentPage('timeline')} />
          <NavItem icon={<Icons.Search />} label="搜索" active={currentPage === 'search'} onClick={() => setCurrentPage('search')} />
          <NavItem icon={<Icons.Report />} label="日报" active={currentPage === 'reports'} onClick={() => setCurrentPage('reports')} />
          <NavItem icon={<Icons.Settings />} label="设置" active={currentPage === 'settings'} onClick={() => setCurrentPage('settings')} />
        </nav>

        <div className="sidebar-footer">
          <div className="recording-status">
            <span className={`status-dot ${status.isRecording ? 'recording' : 'paused'}`} />
            <span>{status.isRecording ? '录制中' : '已暂停'}</span>
          </div>
          <button className="logout-btn" onClick={handleLogout}>
            <Icons.Logout />
          </button>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="main-content">
        {currentPage === 'home' && <HomePage status={status} onStatusChange={loadStatus} />}
        {currentPage === 'timeline' && <TimelinePage />}
        {currentPage === 'search' && <SearchPage />}
        {currentPage === 'reports' && <ReportsPage />}
        {currentPage === 'settings' && <SettingsPage settings={settings} onSettingsChange={loadSettings} />}
      </main>
    </div>
    </>
  )
}

// ===== 导航项组件 =====
function NavItem({ icon, label, active, onClick }: { icon: React.ReactNode; label: string; active: boolean; onClick: () => void }) {
  return (
    <button className={`nav-item ${active ? 'active' : ''}`} onClick={onClick}>
      {icon}
      <span>{label}</span>
    </button>
  )
}

// ===== 首页组件 =====
function HomePage({ status, onStatusChange }: { status: Status; onStatusChange: () => void }) {
  const [dailySummary, setDailySummary] = useState<DailySummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadDailySummary()
  }, [])

  const loadDailySummary = async () => {
    setError(null)
    try {
      const today = new Date().toISOString().split('T')[0]
      console.log('[Home] Loading summary for:', today)
      
      const data = await window.electronAPI.apiRequest({
        method: 'GET',
        endpoint: `/timeline/summary?date=${today}`
      })
      
      console.log('[Home] Summary response:', data)
      
      if (data) {
        // 兼容不同的数据格式
        setDailySummary({
          total_captures: data.total_captures || data.total_events || 0,
          active_hours: data.active_hours || data.activeHours || 0,
          top_apps: data.top_apps || data.topApps || []
        })
      } else {
        setDailySummary(null)
      }
    } catch (e: any) {
      console.error('[Home] Failed to load summary:', e)
      
      if (e.message === 'SESSION_EXPIRED') {
        await window.electronAPI.logout()
        return
      }
      
      // 解析错误
      if (e.message?.includes('fetch failed') || e.message?.includes('ECONNREFUSED')) {
        setError('无法连接服务器')
      } else {
        setError(e.message || '加载失败')
      }
    } finally {
      setLoading(false)
    }
  }

  const handleToggleRecording = async () => {
    await window.electronAPI.toggleRecording()
    onStatusChange()
  }

  const handleTogglePrivacy = async () => {
    await window.electronAPI.togglePrivacy()
    onStatusChange()
  }

  return (
    <div className="home-page">
      <header className="page-header">
        <h1>今日概览</h1>
        <p>{new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })}</p>
      </header>

      <div className="home-grid">
        {/* 录制控制卡片 */}
        <div className="card recording-card">
          <div className={`recording-visual ${status.isRecording ? 'active' : ''}`}>
            <div className="recording-ring">
              <div className="ring-inner">
                {status.isRecording ? <Icons.Record /> : <Icons.Stop />}
              </div>
              {status.isRecording && <div className="ring-pulse" />}
            </div>
          </div>
          <div className="recording-info">
            <h2>{status.isRecording ? '正在录制' : '已暂停'}</h2>
            <p>{status.isRecording ? '屏幕活动记录中...' : '点击开始录制'}</p>
          </div>
          <div className="recording-actions">
            <button className={`btn-primary ${status.isRecording ? 'danger' : ''}`} onClick={handleToggleRecording}>
              {status.isRecording ? '暂停录制' : '开始录制'}
            </button>
            <button className={`btn-secondary ${status.privacyMode ? 'active' : ''}`} onClick={handleTogglePrivacy}>
              <Icons.Shield />
              {status.privacyMode ? '隐私模式中' : '隐私模式'}
            </button>
          </div>
        </div>

        {/* 统计卡片 */}
        <div className="card stats-card">
          <h3>今日统计</h3>
          {loading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : error ? (
            <p className="no-data" style={{ color: 'var(--danger)' }}>{error}</p>
          ) : dailySummary ? (
            <div className="stats-grid">
              <div className="stat-item">
                <span className="stat-value">{dailySummary.total_captures || 0}</span>
                <span className="stat-label">截图数</span>
              </div>
              <div className="stat-item">
                <span className="stat-value">{(dailySummary.active_hours || 0).toFixed(1)}</span>
                <span className="stat-label">活跃小时</span>
              </div>
            </div>
          ) : (
            <p className="no-data">暂无数据</p>
          )}
        </div>

        {/* 常用应用 */}
        <div className="card apps-card">
          <h3>常用应用</h3>
          {loading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : error ? (
            <p className="no-data" style={{ color: 'var(--danger)' }}>{error}</p>
          ) : dailySummary?.top_apps?.length ? (
            <div className="apps-list">
              {dailySummary.top_apps.slice(0, 5).map((app, i) => (
                <div key={i} className="app-item">
                  <span className="app-name">{app.app || app.app_name || '未知应用'}</span>
                  <span className="app-time">{Math.round((app.duration || 0) / 60)}分钟</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="no-data">暂无数据</p>
          )}
        </div>
      </div>
    </div>
  )
}

// ===== 时间轴页面 =====
function TimelinePage() {
  const [frames, setFrames] = useState<TimelineFrame[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [currentIndex, setCurrentIndex] = useState(0)
  const [selectedDate, setSelectedDate] = useState(new Date().toISOString().split('T')[0])
  const [isPlaying, setIsPlaying] = useState(false)
  const [showFullscreen, setShowFullscreen] = useState(false)

  useEffect(() => {
    loadFrames()
  }, [selectedDate])

  useEffect(() => {
    let timer: NodeJS.Timeout
    if (isPlaying && frames.length > 0) {
      timer = setInterval(() => {
        setCurrentIndex(prev => {
          if (prev >= frames.length - 1) {
            setIsPlaying(false)
            return prev
          }
          return prev + 1
        })
      }, 500)
    }
    return () => clearInterval(timer)
  }, [isPlaying, frames.length])

  const loadFrames = async () => {
    setLoading(true)
    setError(null)
    try {
      const start = `${selectedDate}T00:00:00`
      const end = `${selectedDate}T23:59:59`
      console.log('[Timeline] Loading frames:', { start, end })
      
      const data = await window.electronAPI.apiRequest({
        method: 'GET',
        endpoint: `/timeline/frames?start_time=${start}&end_time=${end}&limit=500`
      })
      
      console.log('[Timeline] Response:', { frames: data.frames?.length || 0 })
      
      // 兼容不同的数据格式
      const rawFrames = data.frames || data.items || []
      const mappedFrames = rawFrames.map((f: any) => ({
        id: f.id || f.event_id,
        time: f.time || f.timestamp,
        img_url: f.img_url || f.screenshot_url,
        thumbnail_url: f.thumbnail_url || f.img_url || f.screenshot_url,
        context: f.context || f.window_title || '',
        activity_type: f.activity_type || f.app_name || ''
      }))
      
      setFrames(mappedFrames)
      setCurrentIndex(0)
    } catch (e: any) {
      console.error('[Timeline] Failed to load frames:', e)
      
      if (e.message === 'SESSION_EXPIRED') {
        window.electronAPI.logout()
        return
      }
      
      if (e.message?.includes('fetch failed') || e.message?.includes('ECONNREFUSED')) {
        setError('无法连接服务器')
      } else {
        setError(e.message || '加载失败')
      }
    } finally {
      setLoading(false)
    }
  }

  const currentFrame = frames[currentIndex]

  const handlePrev = () => { setCurrentIndex(Math.max(0, currentIndex - 1)); setIsPlaying(false) }
  const handleNext = () => { setCurrentIndex(Math.min(frames.length - 1, currentIndex + 1)); setIsPlaying(false) }

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if (e.key === 'ArrowLeft') handlePrev()
    if (e.key === 'ArrowRight') handleNext()
    if (e.key === ' ') { e.preventDefault(); setIsPlaying(p => !p) }
    if (e.key === 'Escape') setShowFullscreen(false)
  }, [currentIndex, frames.length])

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [handleKeyDown])

  return (
    <div className="timeline-page">
      <header className="page-header">
        <h1>时间轴</h1>
        <div className="date-picker">
          <Icons.Calendar />
          <input type="date" value={selectedDate} onChange={(e) => setSelectedDate(e.target.value)} />
        </div>
      </header>

      {loading ? (
        <div className="loading-container"><div className="spinner large" /></div>
      ) : error ? (
        <div className="empty-state">
          <Icons.Alert />
          <p style={{ color: 'var(--danger)' }}>{error}</p>
          <button className="btn-secondary" onClick={loadFrames}>重试</button>
        </div>
      ) : frames.length === 0 ? (
        <div className="empty-state">
          <Icons.Timeline />
          <p>该日期没有记录</p>
        </div>
      ) : (
        <div className="timeline-content">
          {/* 主视图 */}
          <div className="timeline-viewer">
            <div className="viewer-main" onClick={() => setShowFullscreen(true)}>
              <img src={currentFrame?.img_url || currentFrame?.thumbnail_url} alt="" />
              
              <button className="viewer-nav prev" onClick={(e) => { e.stopPropagation(); handlePrev() }} disabled={currentIndex === 0}>
                <Icons.ChevronLeft />
              </button>
              <button className="viewer-nav next" onClick={(e) => { e.stopPropagation(); handleNext() }} disabled={currentIndex === frames.length - 1}>
                <Icons.ChevronRight />
              </button>

              <div className="viewer-info">
                <span className="viewer-time">{currentFrame?.time ? new Date(currentFrame.time).toLocaleTimeString('zh-CN') : ''}</span>
                <span className="viewer-context">{currentFrame?.context || currentFrame?.activity_type || ''}</span>
              </div>
            </div>

            {/* 播放控制 */}
            <div className="viewer-controls">
              <button onClick={() => setIsPlaying(!isPlaying)}>
                {isPlaying ? <Icons.Pause /> : <Icons.Play />}
              </button>
              <input
                type="range"
                min={0}
                max={frames.length - 1}
                value={currentIndex}
                onChange={(e) => { setCurrentIndex(parseInt(e.target.value)); setIsPlaying(false) }}
              />
              <span className="frame-counter">{currentIndex + 1} / {frames.length}</span>
            </div>

            {/* 缩略图条 */}
            <div className="thumbnail-strip">
              {frames.map((frame, i) => (
                <button
                  key={i}
                  className={`thumbnail ${i === currentIndex ? 'active' : ''}`}
                  onClick={() => { setCurrentIndex(i); setIsPlaying(false) }}
                >
                  <img src={frame.thumbnail_url || frame.img_url} alt="" />
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 全屏预览 */}
      {showFullscreen && currentFrame && (
        <div className="fullscreen-modal" onClick={() => setShowFullscreen(false)}>
          <img src={currentFrame.img_url || currentFrame.thumbnail_url} alt="" onClick={(e) => e.stopPropagation()} />
          <button className="close-btn" onClick={() => setShowFullscreen(false)}>×</button>
        </div>
      )}
    </div>
  )
}

// ===== 搜索页面 =====

// 思考步骤类型定义
interface ThoughtStep {
  type: 'thought' | 'data'
  step: string
  content: any
  timestamp: number
}

// 聊天消息类型
interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  events?: SearchResult[]
  isStreaming?: boolean
  thoughtSteps?: ThoughtStep[]
}

// 会话类型
interface ChatSession {
  id: string
  title: string
  message_count: number
  updated_at: string
}

function SearchPage() {
  const [query, setQuery] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loading, setLoading] = useState(false)
  const [selectedResult, setSelectedResult] = useState<SearchResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [currentThought, setCurrentThought] = useState<string>('')
  
  // 会话管理
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null)
  const [showSidebar, setShowSidebar] = useState(true)
  const [loadingSessions, setLoadingSessions] = useState(true)
  const [loadingSession, setLoadingSession] = useState(false)
  
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const searchAbortRef = useRef<AbortController | null>(null)

  // 加载会话列表
  const loadSessions = useCallback(async () => {
    try {
      const data = await window.electronAPI.apiRequest({
        method: 'GET',
        endpoint: '/search/sessions'
      })
      setSessions(data.items || [])
    } catch (e) {
      console.error('[Search] Failed to load sessions:', e)
    } finally {
      setLoadingSessions(false)
    }
  }, [])

  // 加载会话消息
  const loadSessionMessages = useCallback(async (sessionId: string) => {
    setLoadingSession(true)
    setCurrentSessionId(sessionId)
    setMessages([])
    setCurrentThought('')
    setLoading(false)

    try {
      const data = await window.electronAPI.apiRequest({
        method: 'GET',
        endpoint: `/search/sessions/${sessionId}`
      })
      
      // 转换消息格式
      const msgs: ChatMessage[] = data.messages.map((m: any) => ({
        id: m.id,
        role: m.role === 'user' ? 'user' : 'assistant',
        content: m.content,
        events: [],
        thoughtSteps: []
      }))
      
      setMessages(msgs)
      setError(null)
    } catch (e) {
      console.error('[Search] Failed to load session:', e)
    } finally {
      setLoadingSession(false)
    }
  }, [])
  
  // 创建新会话
  const createNewSession = useCallback(() => {
    setCurrentSessionId(null)
    setMessages([])
    setQuery('')
    setError(null)
    setCurrentThought('')
    setLoading(false)
  }, [])


  // 删除会话
  const deleteSession = useCallback(async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation()
    try {
      await window.electronAPI.apiRequest({
        method: 'DELETE',
        endpoint: `/search/sessions/${sessionId}`
      })
      setSessions(prev => prev.filter(s => s.id !== sessionId))
      if (currentSessionId === sessionId) {
        setCurrentSessionId(null)
        setMessages([])
      }
    } catch (e) {
      console.error('[Search] Failed to delete session:', e)
    }
  }, [currentSessionId])

  // 初始加载
  useEffect(() => {
    loadSessions()
  }, [loadSessions])

  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, currentThought])

  const stopStreaming = useCallback(() => {
    if (searchAbortRef.current) {
      searchAbortRef.current.abort()
      searchAbortRef.current = null
    }
    setLoading(false)
    setCurrentThought('')
    setMessages(prev => {
      const newMsgs = [...prev]
      const lastMsg = newMsgs[newMsgs.length - 1]
      if (lastMsg && lastMsg.role === 'assistant') {
        lastMsg.isStreaming = false
      }
      return newMsgs
    })
  }, [])

  const handleSearch = async () => {
    if (!query.trim() || loading) return
    
    const userMessage = query.trim()
    const userMsgId = `user-${Date.now()}`
    const assistantMsgId = `assistant-${Date.now()}`
    
    // 添加用户消息
    setMessages(prev => [...prev, {
      id: userMsgId,
      role: 'user',
      content: userMessage
    }])
    
    // 添加空的助手消息
    setMessages(prev => [...prev, {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      isStreaming: true,
      thoughtSteps: []
    }])
    
    setQuery('')
    setLoading(true)
    setError(null)
    setCurrentThought('')
    
    try {
      const settings = await window.electronAPI.getSettings()
      const statusData = await window.electronAPI.getStatus()
      
      if (!statusData.accessToken) {
        setError('未登录，请先登录')
        setLoading(false)
        return
      }
      
      // 调用流式接口
      const abortController = new AbortController()
      const response = await fetch(`${settings.apiBaseUrl}/search/ask/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${statusData.accessToken}`
        },
        body: JSON.stringify({
          question: userMessage,
          session_id: currentSessionId || undefined
        }),
        signal: abortController.signal
      })
      searchAbortRef.current = abortController
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`)
      }
      
      if (!response.body) {
        throw new Error('Response body is null')
      }
      
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let accumulatedContent = ''
      const thoughtSteps: ThoughtStep[] = []
      let newSessionId: string | null = null
      let relatedEvents: SearchResult[] = []
      
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          
          const dataStr = line.slice(6).trim()
          if (!dataStr || dataStr === '[DONE]') continue
          
          try {
            const data = JSON.parse(dataStr)
            
            switch (data.type) {
              case 'thought':
              case 'data':
                const thoughtMsg = data.content?.message || ''
                setCurrentThought(thoughtMsg)
                
                if (thoughtMsg) {
                  const isComplete = thoughtMsg.startsWith('✓')
                  const existingIdx = thoughtSteps.findIndex(s => s.step === data.step)
                  
                  if (existingIdx >= 0) {
                    thoughtSteps[existingIdx] = { ...data, content: { ...data.content, isComplete } }
                  } else {
                    thoughtSteps.push({ ...data, content: { ...data.content, isComplete } })
                  }
                  
                  setMessages(prev => {
                    const newMsgs = [...prev]
                    const lastMsg = newMsgs[newMsgs.length - 1]
                    if (lastMsg && lastMsg.role === 'assistant') {
                      lastMsg.thoughtSteps = [...thoughtSteps]
                    }
                    return newMsgs
                  })
                }
                break
                
              case 'answer':
                accumulatedContent += data.content || ''
                setMessages(prev => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.role === 'assistant') {
                    lastMsg.content = accumulatedContent
                  }
                  return newMsgs
                })
                break
                
              case 'related_events':
                relatedEvents = (data.content || []).map((event: any, index: number) => ({
                  id: event.id || `result-${index}`,
                  timestamp: event.timestamp || new Date().toISOString(),
                  screenshot_url: event.screenshot_url || '',
                  thumbnail_url: event.thumbnail_url || event.screenshot_url || '',
                  similarity: 1.0,
                  window_title: event.window_title || '',
                  app_name: event.app_name || '未知应用',
                  ocr_summary: event.ocr_summary || event.ocr_text || ''
                }))
                setMessages(prev => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.role === 'assistant') {
                    lastMsg.events = relatedEvents
                  }
                  return newMsgs
                })
                break
                
              case 'done':
                if (data.session_id) {
                  newSessionId = data.session_id
                  setCurrentSessionId(data.session_id)
                }
                setMessages(prev => {
                  const newMsgs = [...prev]
                  const lastMsg = newMsgs[newMsgs.length - 1]
                  if (lastMsg && lastMsg.role === 'assistant') {
                    lastMsg.isStreaming = false
                  }
                  return newMsgs
                })
                break
                
              case 'error':
                setError(data.content?.message || '对话失败')
                break
            }
          } catch (e) {
            console.warn('[Search] Failed to parse SSE:', dataStr)
          }
        }
      }
      
      // 刷新会话列表
      if (newSessionId) {
        loadSessions()
      }
      
    } catch (e: any) {
      if (e?.name === 'AbortError') {
        // 用户主动终止
        return
      }
      console.error('[Search] Stream error:', e)
      let errorMsg = '搜索失败'
      if (e.message) {
        if (e.message.includes('fetch failed') || e.message.includes('ECONNREFUSED')) {
          errorMsg = '无法连接服务器'
        } else if (e.message.includes('HTTP 401')) {
          errorMsg = '登录已过期，请重新登录'
          window.electronAPI.logout()
        } else {
          errorMsg = e.message
        }
      }
      setError(errorMsg)
      
      // 移除失败的助手消息
      setMessages(prev => prev.filter(m => m.id !== `assistant-${Date.now()}`))
    } finally {
      setLoading(false)
      setCurrentThought('')
      searchAbortRef.current = null
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !loading) handleSearch()
  }

  // 渲染思考步骤
  const renderThoughtSteps = (steps: ThoughtStep[]) => {
    if (!steps || steps.length === 0) return null
    const completedSteps = steps.filter(s => s.content?.message?.startsWith('✓'))
    
    return (
      <div className="thought-steps-inline">
        {completedSteps.map((step, idx) => (
          <div key={idx} className="thought-step-item">
            <span className="thought-check">✓</span>
            <span>{step.content?.message?.replace(/^✓\s*/, '')}</span>
          </div>
        ))}
      </div>
    )
  }

  return (
    <div className="search-page-v2">
      {/* 侧边栏 - 会话列表 */}
      {showSidebar && (
        <div className="search-sidebar">
          <div className="sidebar-header">
            <button className="btn-new-chat" onClick={createNewSession}>
              <Icons.Plus /> 新对话
            </button>
          </div>
          
          <div className="sessions-list">
            {loadingSessions ? (
              <div className="sessions-loading">
                <div className="spinner small" />
              </div>
            ) : sessions.length === 0 ? (
              <div className="sessions-empty">暂无对话记录</div>
            ) : (
              sessions.map(session => (
                <div
                  key={session.id}
                  className={`session-item ${currentSessionId === session.id ? 'active' : ''}`}
                  onClick={() => loadSessionMessages(session.id)}
                >
                  <Icons.MessageSquare />
                  <div className="session-info">
                    <span className="session-title">{session.title}</span>
                    <span className="session-count">{session.message_count} 条消息</span>
                  </div>
                  <button
                    className="session-delete"
                    onClick={(e) => deleteSession(session.id, e)}
                  >
                    <Icons.Trash />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}
      
      {/* 主内容区 */}
      <div className="search-main">
        {/* 标题栏 */}
        <header className="search-header">
          <button className="btn-toggle-sidebar" onClick={() => setShowSidebar(!showSidebar)}>
            {showSidebar ? <Icons.ChevronLeft /> : <Icons.ChevronRight />}
          </button>
          <div className="header-title">
            <h1>智能搜索</h1>
            <span>多轮对话，智能检索你的屏幕记忆</span>
          </div>
        </header>
        
        {/* 消息区域 */}
        <div className="messages-container">
          {loadingSession ? (
            <div className="empty-state">
              <div className="spinner small" />
              <p style={{ marginTop: 12 }}>正在切换对话...</p>
            </div>
          ) : messages.length === 0 ? (
            <div className="empty-state">
              <Icons.Sparkles />
              <h3>开始对话</h3>
              <p>我可以帮你搜索屏幕历史，也可以和你闲聊</p>
              <div className="suggestions">
                {['昨天我做了什么？', '找找关于前端的内容', '你好，介绍一下自己'].map(s => (
                  <button key={s} className="suggestion-btn" onClick={() => setQuery(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="messages-list">
              {messages.map(msg => (
                <div key={msg.id} className={`message ${msg.role}`}>
                  <div className="message-bubble">
                    {/* 思考步骤 */}
                    {msg.role === 'assistant' && renderThoughtSteps(msg.thoughtSteps || [])}
                    
                    {/* 当前思考状态 */}
                    {msg.isStreaming && !msg.content && currentThought && (
                      <div className="thinking-indicator">
                        <div className="spinner small" />
                        <span>{currentThought}</span>
                      </div>
                    )}
                    
                    {/* 消息内容 */}
                    {msg.content && (
                      <p className="message-content">
                        {msg.content}
                        {msg.isStreaming && <span className="cursor">|</span>}
                      </p>
                    )}
                    
                    {/* 相关截图 */}
                    {msg.events && msg.events.length > 0 && (
                      <div className="related-events">
                        <div className="events-header">
                          <Icons.Image /> 相关记录 ({msg.events.length})
                        </div>
                        <div className="events-grid">
                          {msg.events.slice(0, 5).map(event => (
                            <div
                              key={event.id}
                              className="event-card"
                              onClick={() => setSelectedResult(event)}
                            >
                              {event.thumbnail_url ? (
                                <img src={event.thumbnail_url} alt="" />
                              ) : (
                                <div className="no-image">无图片</div>
                              )}
                              <span className="event-time">
                                {new Date(event.timestamp).toLocaleString('zh-CN')}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ))}
              
              {/* 加载中 */}
              {loading && messages[messages.length - 1]?.role === 'user' && (
                <div className="message assistant">
                  <div className="message-bubble">
                    <div className="thinking-indicator">
                      <div className="spinner small" />
                      <span>{currentThought || '正在思考...'}</span>
                    </div>
                  </div>
                </div>
              )}
              
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>
        
        {/* 错误提示 */}
        {error && (
          <div className="error-banner">
            <Icons.Alert />
            <span>{error}</span>
            <button onClick={() => setError(null)}>×</button>
          </div>
        )}
        
        {/* 输入区域 */}
        <div className="input-container">
          <div className="input-box">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="和我对话，或者问我关于屏幕历史的问题..."
            />
            {loading ? (
              <button onClick={stopStreaming} className="btn-ghost">
                <div className="spinner small" /> 终止
              </button>
            ) : (
              <button onClick={handleSearch} disabled={!query.trim() || loading}>
                <Icons.Send />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* 详情弹窗 */}
      {selectedResult && (
        <div className="detail-modal" onClick={() => setSelectedResult(null)}>
          <div className="detail-content" onClick={(e) => e.stopPropagation()}>
            {selectedResult.screenshot_url ? (
              <img src={selectedResult.screenshot_url} alt="" />
            ) : (
              <div className="no-image large">无图片</div>
            )}
            <div className="detail-info">
              <h3>{selectedResult.app_name || '未知应用'}</h3>
              <p>{selectedResult.window_title}</p>
              <span>{new Date(selectedResult.timestamp).toLocaleString('zh-CN')}</span>
              {selectedResult.ocr_summary && <p className="detail-summary">{selectedResult.ocr_summary}</p>}
            </div>
            <button className="close-btn" onClick={() => setSelectedResult(null)}>×</button>
          </div>
        </div>
      )}
    </div>
  )
}

// ===== 日报页面 =====

// 生成阶段的中文描述
const STAGE_LABELS: Record<string, string> = {
  loading: '加载数据',
  analyzing: '分析时段',
  summarizing: '汇总摘要',
  finalizing: '生成报告'
}

function ReportsPage() {
  const [reports, setReports] = useState<Report[]>([])
  const [selectedReport, setSelectedReport] = useState<Report | null>(null)
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [generateError, setGenerateError] = useState<string | null>(null)
  
  // 流式生成状态
  const [generatingStage, setGeneratingStage] = useState<string>('')
  const [generatingMessage, setGeneratingMessage] = useState<string>('')
  const [generatingProgress, setGeneratingProgress] = useState<number>(0)
  
  // 重新生成和删除状态
  const [regeneratingId, setRegeneratingId] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  useEffect(() => {
    loadReports()
  }, [])

  const loadReports = async () => {
    setLoading(true)
    setError(null)
    try {
      console.log('[Reports] Loading reports...')
      const data = await window.electronAPI.apiRequest({
        method: 'GET',
        endpoint: '/reports?limit=30'
      })
      console.log('[Reports] Response:', data)
      setReports(data.items || data.reports || [])
    } catch (e: any) {
      console.error('[Reports] Failed to load:', e)
      if (e.message === 'SESSION_EXPIRED') {
        window.electronAPI.logout()
        return
      }
      setError(e.message || '加载失败')
    } finally {
      setLoading(false)
    }
  }

  const loadReportDetail = async (id: string) => {
    try {
      console.log('[Reports] Loading detail:', id)
      const data = await window.electronAPI.apiRequest({
        method: 'GET',
        endpoint: `/reports/${id}`
      })
      console.log('[Reports] Detail response:', data)
      setSelectedReport(data)
    } catch (e: any) {
      console.error('[Reports] Failed to load detail:', e)
    }
  }

  // 流式生成日报
  const generateReport = useCallback(async (regenerate: boolean = false, reportDate?: string) => {
    setGenerating(true)
    setGenerateError(null)
    setGeneratingStage('')
    setGeneratingMessage('')
    setGeneratingProgress(0)
    
    const date = reportDate || new Date().toISOString().split('T')[0]
    console.log('[Reports] Generating for:', date, 'regenerate:', regenerate)
    
    // 设置事件监听
    const cleanup = window.electronAPI.onStreamEvent((data) => {
      console.log('[Reports] Stream event:', data.type, data)
      switch (data.type) {
        case 'stage':
          setGeneratingStage(data.stage || '')
          setGeneratingMessage(data.message || '')
          setGeneratingProgress(data.progress || 0)
          break
        case 'report':
          // 报告内容生成完成
          console.log('[Reports] Report content received, length:', data.content?.length)
          break
        case 'done':
          // 生成完成
          console.log('[Reports] Generation done, report_id:', data.report_id)
          setGenerating(false)
          setRegeneratingId(null)
          setGeneratingStage('')
          setGeneratingMessage('')
          setGeneratingProgress(0)
          // 先重新加载列表
          loadReports().then(() => {
            // 然后加载详情
            if (data.report_id) {
              console.log('[Reports] Loading report detail:', data.report_id)
              loadReportDetail(data.report_id)
            }
          })
          cleanup()
          break
        case 'error':
          console.error('[Reports] Generation error:', data.message)
          setGenerateError(data.message || '生成失败')
          setGenerating(false)
          setRegeneratingId(null)
          setGeneratingStage('')
          setGeneratingMessage('')
          setGeneratingProgress(0)
          cleanup()
          break
      }
    })
    
    try {
      await window.electronAPI.apiStreamRequest({
        method: 'POST',
        endpoint: '/reports/generate/stream',
        body: { date, regenerate }
      })
    } catch (e: any) {
      console.error('[Reports] Failed to generate:', e)
      setGenerateError(e.message || '生成失败')
      setGenerating(false)
      setRegeneratingId(null)
      cleanup()
    }
  }, [loadReports, loadReportDetail])

  // 重新生成指定日报
  const regenerateReport = useCallback(async (reportId: string, reportDate: string) => {
    setRegeneratingId(reportId)
    await generateReport(true, reportDate)
  }, [generateReport])

  // 删除日报
  const deleteReport = useCallback(async (reportId: string) => {
    if (!confirm('确定要删除这份日报吗？')) return
    
    setDeletingId(reportId)
    try {
      console.log('[Reports] Deleting report:', reportId)
      const response = await window.electronAPI.apiRequest({
        method: 'DELETE',
        endpoint: `/reports/${reportId}`
      })
      console.log('[Reports] Delete response:', response)
      
      // 删除成功后更新状态
      setReports(prev => prev.filter(r => r.id !== reportId))
      if (selectedReport?.id === reportId) {
        setSelectedReport(null)
      }
      console.log('[Reports] Report deleted successfully')
    } catch (e: any) {
      console.error('[Reports] Failed to delete:', e)
      setGenerateError(e.message || '删除失败')
    } finally {
      setDeletingId(null)
    }
  }, [selectedReport])

  // 生成今日日报（智能判断是否需要重新生成）
  const generateTodayReport = useCallback(async () => {
    const today = new Date().toISOString().split('T')[0]
    // 检查是否已有今日日报
    const existingReport = reports.find(r => r.report_date.startsWith(today))
    
    if (existingReport) {
      console.log('[Reports] Found existing today report, regenerating...')
      // 已有日报，强制重新生成
      await generateReport(true, today)
    } else {
      console.log('[Reports] No existing today report, generating new...')
      // 没有日报，生成新的
      await generateReport(false, today)
    }
  }, [reports, generateReport])

  return (
    <div className="reports-page">
      <header className="page-header">
        <h1>日报</h1>
        <button className="btn-primary" onClick={generateTodayReport} disabled={generating}>
          {generating && !regeneratingId ? <div className="spinner small" /> : <Icons.Sparkles />}
          {generating && !regeneratingId ? '生成中...' : '生成今日日报'}
        </button>
      </header>
      
      {/* 生成进度展示 */}
      {generating && (
        <div className="generate-progress-card">
          <div className="progress-header">
            <div className="spinner small" />
            <span className="progress-stage">{STAGE_LABELS[generatingStage] || '准备中'}</span>
          </div>
          <div className="progress-bar-container">
            <div 
              className="progress-bar-fill" 
              style={{ width: `${generatingProgress * 100}%` }}
            />
          </div>
          <p className="progress-message">{generatingMessage || '正在初始化...'}</p>
          <div className="progress-stages">
            {['loading', 'analyzing', 'summarizing', 'finalizing'].map((stage, index) => {
              const isActive = generatingStage === stage
              const isPast = ['loading', 'analyzing', 'summarizing', 'finalizing'].indexOf(generatingStage) > index
              return (
                <div key={stage} className={`stage-dot ${isActive ? 'active' : ''} ${isPast ? 'past' : ''}`}>
                  <div className="dot" />
                  <span>{STAGE_LABELS[stage]}</span>
                </div>
              )
            })}
          </div>
        </div>
      )}
      
      {/* 生成错误提示 */}
      {generateError && (
        <div className="error-state" style={{ margin: '0 0 16px 0' }}>
          <Icons.Alert />
          <p>{generateError}</p>
          <button className="btn-secondary" onClick={() => setGenerateError(null)}>关闭</button>
        </div>
      )}

      <div className="reports-layout">
        {/* 日报列表 */}
        <div className="reports-list">
          {loading ? (
            <div className="loading-spinner"><div className="spinner" /></div>
          ) : error ? (
            <div className="empty-state small">
              <Icons.Alert />
              <p style={{ color: 'var(--danger)' }}>{error}</p>
              <button className="btn-secondary" onClick={loadReports}>重试</button>
            </div>
          ) : reports.length === 0 ? (
            <div className="empty-state small">
              <Icons.Report />
              <p>暂无日报</p>
            </div>
          ) : (
            reports.map((report) => (
              <button
                key={report.id}
                className={`report-item ${selectedReport?.id === report.id ? 'active' : ''}`}
                onClick={() => loadReportDetail(report.id)}
              >
                <Icons.Calendar />
                <span>{new Date(report.report_date).toLocaleDateString('zh-CN')}</span>
                <span className={`status ${report.status}`}>{report.status === 'published' ? '已发布' : '草稿'}</span>
              </button>
            ))
          )}
        </div>

        {/* 日报详情 */}
        <div className="report-detail">
          {selectedReport ? (
            <>
              <div className="report-header">
                <h2>{new Date(selectedReport.report_date).toLocaleDateString('zh-CN')} 日报</h2>
                <div className="report-actions">
                  <button 
                    className="btn-secondary btn-small"
                    onClick={() => regenerateReport(selectedReport.id, selectedReport.report_date)}
                    disabled={generating || deletingId === selectedReport.id}
                  >
                    {regeneratingId === selectedReport.id ? (
                      <><div className="spinner small" /> 生成中</>
                    ) : (
                      <><Icons.Sparkles /> 重新生成</>
                    )}
                  </button>
                  <button 
                    className="btn-danger btn-small"
                    onClick={() => deleteReport(selectedReport.id)}
                    disabled={generating || deletingId === selectedReport.id}
                  >
                    {deletingId === selectedReport.id ? (
                      <><div className="spinner small" /> 删除中</>
                    ) : (
                      <><Icons.Trash /> 删除</>
                    )}
                  </button>
                </div>
              </div>
              <div className="report-content markdown">
                {selectedReport.content ? (
                  <div dangerouslySetInnerHTML={{ __html: selectedReport.content.replace(/\n/g, '<br/>') }} />
                ) : (
                  <p className="no-content">正在生成中...</p>
                )}
              </div>
            </>
          ) : (
            <div className="empty-state">
              <Icons.Report />
              <p>选择一份日报查看</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ===== 设置页面 =====
function SettingsPage({ settings, onSettingsChange }: { settings: Settings; onSettingsChange: () => void }) {
  const [localSettings, setLocalSettings] = useState(settings)
  const [saving, setSaving] = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [showApiKey, setShowApiKey] = useState(false)

  useEffect(() => {
    setLocalSettings(settings)
  }, [settings])

  const handleSave = async () => {
    setSaving(true)
    try {
      await window.electronAPI.saveSettings(localSettings)
      onSettingsChange()
    } catch (e) {
      console.error('Failed to save settings:', e)
    } finally {
      setSaving(false)
    }
  }

  const handleResetLLM = () => {
    setLocalSettings(prev => ({ ...prev, llmApiKey: '', llmBaseUrl: '', llmModel: '', visionModel: '' }))
  }

  return (
    <div className="settings-page">
      <header className="page-header">
        <h1>设置</h1>
      </header>

      <div className="settings-content">
        {/* 截图间隔设置 */}
        <div className="setting-group">
          <label>截图间隔</label>
          <div className="setting-options">
            {[
              { value: 3000, label: '3 秒' },
              { value: 5000, label: '5 秒' },
              { value: 10000, label: '10 秒' },
              { value: 30000, label: '30 秒' },
            ].map(opt => (
              <button
                key={opt.value}
                className={`option-btn ${localSettings.captureInterval === opt.value ? 'active' : ''}`}
                onClick={() => setLocalSettings(prev => ({ ...prev, captureInterval: opt.value }))}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <span className="setting-hint">更短的间隔会捕获更多细节，但占用更多存储空间</span>
        </div>

        {/* AI 模型配置区 */}
        <div className="setting-section">
          <div className="setting-section-header">
            <h2>AI 模型配置</h2>
            <button className="btn-text" onClick={handleResetLLM}>重置为默认</button>
          </div>
          <span className="setting-section-hint">配置你自己的 LLM 服务，留空则使用服务端默认配置</span>

          {/* API Key */}
          <div className="setting-group">
            <label>API Key</label>
            <div className="setting-input-row">
              <input
                type={showApiKey ? 'text' : 'password'}
                value={localSettings.llmApiKey}
                onChange={(e) => setLocalSettings(prev => ({ ...prev, llmApiKey: e.target.value }))}
                placeholder="sk-xxxx 或留空使用默认"
              />
              <button className="btn-icon" onClick={() => setShowApiKey(!showApiKey)}>
                {showApiKey ? <Icons.EyeOff /> : <Icons.Eye />}
              </button>
            </div>
          </div>

          {/* Base URL */}
          <div className="setting-group">
            <label>API Base URL</label>
            <div className="setting-input-row">
              <input
                type="text"
                value={localSettings.llmBaseUrl}
                onChange={(e) => setLocalSettings(prev => ({ ...prev, llmBaseUrl: e.target.value }))}
                placeholder="如 https://api.openai.com/v1"
              />
            </div>
            <span className="setting-hint">OpenAI 兼容接口地址，支持各类代理和第三方服务</span>
          </div>

          {/* 模型名称 */}
          <div className="setting-group">
            <label>对话模型</label>
            <div className="setting-input-row">
              <input
                type="text"
                value={localSettings.llmModel}
                onChange={(e) => setLocalSettings(prev => ({ ...prev, llmModel: e.target.value }))}
                placeholder="如 gpt-4o-mini、gemini-2.0-flash"
              />
            </div>
            <span className="setting-hint">用于搜索问答和日报生成</span>
          </div>

          {/* 视觉模型 */}
          <div className="setting-group">
            <label>图片分析模型</label>
            <div className="setting-input-row">
              <input
                type="text"
                value={localSettings.visionModel}
                onChange={(e) => setLocalSettings(prev => ({ ...prev, visionModel: e.target.value }))}
                placeholder="如 gpt-4o、gemini-2.0-flash"
              />
            </div>
            <span className="setting-hint">用于分析截图内容，需支持多模态/视觉功能</span>
          </div>
        </div>

        {/* 高级设置折叠区 */}
        <div className="setting-group">
          <button className="btn-link" onClick={() => setShowAdvanced(!showAdvanced)}>
            {showAdvanced ? '隐藏高级设置 ▲' : '显示高级设置 ▼'}
          </button>
        </div>

        {showAdvanced && (
          <div className="setting-group advanced">
            <label>后端 API 地址</label>
            <div className="setting-input-row">
              <input
                type="text"
                value={localSettings.apiBaseUrl}
                onChange={(e) => setLocalSettings(prev => ({ ...prev, apiBaseUrl: e.target.value }))}
              />
            </div>
            <span className="setting-hint">仅在自托管部署时需要修改，默认 http://localhost/api/v1</span>
          </div>
        )}

        <button className="btn-primary save-btn" onClick={handleSave} disabled={saving}>
          {saving ? <div className="spinner small" /> : <Icons.Check />}
          保存设置
        </button>
      </div>
    </div>
  )
}

export default App
