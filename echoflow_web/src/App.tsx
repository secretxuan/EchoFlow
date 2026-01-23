import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from '@/stores/auth'
import Layout from '@/components/Layout'
import { ToastContainer } from '@/components/Toast'
import LoginPage from '@/pages/Login'
import HomePage from '@/pages/Home'
import TimelinePage from '@/pages/Timeline'
import SearchPage from '@/pages/Search'
import SettingsPage from '@/pages/Settings'
import ReportPage from '@/pages/Report'
import DownloadPage from '@/pages/Download'

// 受保护路由
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuthStore()
  
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }
  
  return <>{children}</>
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/download" element={<DownloadPage />} />
        
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route index element={<HomePage />} />
          <Route path="timeline" element={<TimelinePage />} />
          <Route path="search" element={<SearchPage />} />
          <Route path="reports" element={<ReportPage />} />
          <Route path="reports/:id" element={<ReportPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
        
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      
      {/* 全局 Toast 通知 */}
      <ToastContainer />
    </BrowserRouter>
  )
}

export default App

