import { useState } from 'react'
import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Home, 
  Clock, 
  Search, 
  FileText, 
  Settings, 
  LogOut,
  Sparkles,
  User,
  ChevronDown,
  Download,
  Monitor
} from 'lucide-react'
import { useAuthStore } from '@/stores/auth'
import { toast } from '@/stores/toast'
import { cn } from '@/lib/utils'

const navItems = [
  { path: '/', icon: Home, label: '首页' },
  { path: '/timeline', icon: Clock, label: '时间轴' },
  { path: '/search', icon: Search, label: '搜索' },
  { path: '/reports', icon: FileText, label: '日报' },
  { path: '/settings', icon: Settings, label: '设置' },
]

export default function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const [showUserMenu, setShowUserMenu] = useState(false)
  
  const handleLogout = () => {
    logout()
    toast.success('已退出登录')
    navigate('/login')
  }
  
  return (
    <div className="min-h-screen bg-base flex">
      {/* 侧边栏 */}
      <aside className="w-64 fixed h-screen bg-surface border-r border-white/5">
        <div className="p-6">
          {/* Logo */}
          <div className="flex items-center gap-3 mb-8">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-primary to-purple-600 flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="text-xl font-semibold text-text-primary">EchoFlow</span>
          </div>
          
          {/* 导航 */}
          <nav className="space-y-1">
            {navItems.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-200',
                    isActive
                      ? 'bg-primary/10 text-primary'
                      : 'text-text-secondary hover:bg-white/5 hover:text-text-primary'
                  )
                }
              >
                <item.icon className="w-5 h-5" />
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>
          
          {/* 下载客户端提示 */}
          <div className="mt-8 p-4 rounded-xl bg-gradient-to-br from-primary/10 to-purple-600/10 border border-primary/20">
            <div className="flex items-center gap-2 text-primary mb-2">
              <Monitor className="w-4 h-4" />
              <span className="text-sm font-medium">桌面客户端</span>
            </div>
            <p className="text-xs text-text-secondary mb-3">
              下载桌面客户端开始录制屏幕
            </p>
            <button
              onClick={() => toast.info('桌面客户端下载即将推出')}
              className="w-full px-3 py-2 rounded-lg bg-primary/20 hover:bg-primary/30 text-primary text-sm transition-colors flex items-center justify-center gap-2"
            >
              <Download className="w-4 h-4" />
              下载客户端
            </button>
          </div>
        </div>
        
        {/* 底部用户信息 */}
        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-white/5">
          <div className="relative">
            <button
              onClick={() => setShowUserMenu(!showUserMenu)}
              className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/5 transition-colors"
            >
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-gradient-to-br from-primary to-purple-600 flex items-center justify-center">
                  <span className="text-sm font-medium text-white">
                    {user?.nickname?.[0] || user?.email?.[0]?.toUpperCase() || 'U'}
                  </span>
                </div>
                <div className="text-left">
                  <p className="text-sm font-medium text-text-primary truncate max-w-[120px]">
                    {user?.nickname || user?.email?.split('@')[0]}
                  </p>
                  <p className="text-xs text-text-secondary capitalize">
                    {user?.subscription_tier || 'Free'}
                  </p>
                </div>
              </div>
              <ChevronDown className={cn(
                "w-4 h-4 text-text-secondary transition-transform",
                showUserMenu && "rotate-180"
              )} />
            </button>
            
            {/* 用户菜单 */}
            <AnimatePresence>
              {showUserMenu && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: 10 }}
                  className="absolute bottom-full left-0 right-0 mb-2 p-2 rounded-xl bg-surface border border-white/10 shadow-xl"
                >
                  <div className="px-3 py-2 border-b border-white/5 mb-2">
                    <p className="text-xs text-text-secondary">登录账户</p>
                    <p className="text-sm text-text-primary truncate">{user?.email}</p>
                  </div>
                  
                  <NavLink
                    to="/settings"
                    onClick={() => setShowUserMenu(false)}
                    className="flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-white/5 text-text-secondary hover:text-text-primary transition-colors"
                  >
                    <User className="w-4 h-4" />
                    <span className="text-sm">个人设置</span>
                  </NavLink>
                  
                  <button
                    onClick={() => {
                      setShowUserMenu(false)
                      handleLogout()
                    }}
                    className="w-full flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-danger/10 text-text-secondary hover:text-danger transition-colors"
                  >
                    <LogOut className="w-4 h-4" />
                    <span className="text-sm">退出登录</span>
                  </button>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </aside>
      
      {/* 主内容区 */}
      <main className="flex-1 ml-64">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="p-8"
        >
          <Outlet />
        </motion.div>
      </main>
    </div>
  )
}
