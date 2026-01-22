import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { 
  Sparkles, 
  Clock, 
  TrendingUp, 
  FileText,
  ArrowRight,
  RefreshCw
} from 'lucide-react'
import { Card, GlassCard } from '@/components/Card'
import { Button } from '@/components/Button'
import { api } from '@/lib/api'
import { formatDate } from '@/lib/utils'
import ReactMarkdown from 'react-markdown'

export default function HomePage() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [summary, setSummary] = useState<any>(null)
  const [todayReport, setTodayReport] = useState<any>(null)
  const [generating, setGenerating] = useState(false)
  
  useEffect(() => {
    loadData()
  }, [])
  
  const loadData = async () => {
    setLoading(true)
    try {
      const [summaryRes, reportRes] = await Promise.all([
        api.get('/timeline/summary'),
        api.get('/reports/today')
      ])
      setSummary(summaryRes.data)
      setTodayReport(reportRes.data.exists ? reportRes.data.report : null)
    } catch (error) {
      console.error('Failed to load data:', error)
    } finally {
      setLoading(false)
    }
  }
  
  const generateReport = async () => {
    setGenerating(true)
    try {
      const response = await api.post('/reports/generate', { regenerate: true })
      setTodayReport(response.data)
    } catch (error) {
      console.error('Failed to generate report:', error)
    } finally {
      setGenerating(false)
    }
  }
  
  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
      </div>
    )
  }
  
  return (
    <div className="space-y-8">
      {/* 标题 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-text-primary">
            {formatDate(new Date())}
          </h1>
          <p className="text-text-secondary mt-1">今日概览</p>
        </div>
        <Button
          variant="secondary"
          icon={<RefreshCw className="w-4 h-4" />}
          onClick={loadData}
        >
          刷新
        </Button>
      </div>
      
      {/* 日报卡片 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
      >
        <GlassCard className="relative overflow-hidden">
          {/* 背景装饰 */}
          <div className="absolute top-0 right-0 w-64 h-64 bg-gradient-to-br from-primary/20 to-purple-600/20 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2" />
          
          <div className="relative z-10">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 rounded-xl bg-primary/20">
                <Sparkles className="w-5 h-5 text-primary" />
              </div>
              <h2 className="text-xl font-semibold text-text-primary">AI 日报摘要</h2>
            </div>
            
            {todayReport ? (
              <div className="prose prose-invert max-w-none">
                <p className="text-text-secondary leading-relaxed">
                  {todayReport.executive_summary || '今日暂无活动数据'}
                </p>
                
                {todayReport.productivity_score && (
                  <div className="flex items-center gap-4 mt-4 p-4 rounded-xl bg-white/5">
                    <div className="relative w-16 h-16">
                      <svg className="w-16 h-16 transform -rotate-90">
                        <circle
                          cx="32"
                          cy="32"
                          r="28"
                          stroke="currentColor"
                          strokeWidth="4"
                          fill="none"
                          className="text-white/10"
                        />
                        <circle
                          cx="32"
                          cy="32"
                          r="28"
                          stroke="currentColor"
                          strokeWidth="4"
                          fill="none"
                          className="text-primary"
                          strokeDasharray={`${todayReport.productivity_score * 1.76} 176`}
                          strokeLinecap="round"
                        />
                      </svg>
                      <span className="absolute inset-0 flex items-center justify-center text-lg font-bold text-text-primary">
                        {todayReport.productivity_score}
                      </span>
                    </div>
                    <div>
                      <p className="font-medium text-text-primary">生产力指数</p>
                      <p className="text-sm text-text-secondary">今日整体效率评分</p>
                    </div>
                  </div>
                )}
                
                <Button
                  variant="ghost"
                  className="mt-4"
                  icon={<ArrowRight className="w-4 h-4" />}
                  onClick={() => navigate(`/reports/${todayReport.id}`)}
                >
                  查看完整日报
                </Button>
              </div>
            ) : (
              <div className="text-center py-8">
                <p className="text-text-secondary mb-4">今日日报尚未生成</p>
                <Button
                  icon={<Sparkles className="w-4 h-4" />}
                  loading={generating}
                  onClick={generateReport}
                >
                  立即生成日报
                </Button>
              </div>
            )}
          </div>
        </GlassCard>
      </motion.div>
      
      {/* 统计卡片网格 */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
        >
          <Card hover onClick={() => navigate('/timeline')}>
            <Clock className="w-8 h-8 text-primary mb-3" />
            <p className="text-3xl font-bold text-text-primary">
              {summary?.total_events || 0}
            </p>
            <p className="text-text-secondary">今日记录</p>
          </Card>
        </motion.div>
        
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
        >
          <Card hover>
            <TrendingUp className="w-8 h-8 text-success mb-3" />
            <p className="text-3xl font-bold text-text-primary">
              {Object.keys(summary?.app_distribution || {}).length}
            </p>
            <p className="text-text-secondary">使用的应用</p>
          </Card>
        </motion.div>
        
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
        >
          <Card hover onClick={() => navigate('/reports')}>
            <FileText className="w-8 h-8 text-warning mb-3" />
            <p className="text-3xl font-bold text-text-primary">
              {todayReport?.key_achievements?.length || 0}
            </p>
            <p className="text-text-secondary">关键成就</p>
          </Card>
        </motion.div>
        
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
        >
          <Card hover onClick={() => navigate('/search')}>
            <Sparkles className="w-8 h-8 text-purple-500 mb-3" />
            <p className="text-3xl font-bold text-text-primary">AI</p>
            <p className="text-text-secondary">智能搜索</p>
          </Card>
        </motion.div>
      </div>
      
      {/* 最近帧预览 */}
      {summary?.key_frames?.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.6 }}
        >
          <Card>
            <h3 className="text-lg font-semibold text-text-primary mb-4">最近活动</h3>
            <div className="flex gap-4 overflow-x-auto pb-2">
              {summary.key_frames.map((frame: any, index: number) => (
                <div
                  key={index}
                  className="flex-shrink-0 w-48 cursor-pointer group"
                  onClick={() => navigate('/timeline')}
                >
                  <div className="relative aspect-video rounded-xl overflow-hidden bg-white/5">
                    {frame.thumbnail_url ? (
                      <img
                        src={frame.thumbnail_url}
                        alt={frame.context}
                        className="w-full h-full object-cover group-hover:scale-110 transition-transform duration-300"
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center text-text-muted">
                        <Clock className="w-8 h-8" />
                      </div>
                    )}
                  </div>
                  <p className="text-sm text-text-secondary mt-2 truncate">
                    {frame.context || '未知活动'}
                  </p>
                </div>
              ))}
            </div>
          </Card>
        </motion.div>
      )}
    </div>
  )
}

