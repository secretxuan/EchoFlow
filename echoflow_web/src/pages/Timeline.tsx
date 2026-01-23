import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  ChevronLeft, 
  ChevronRight, 
  Calendar,
  ZoomIn,
  Trash2,
  MessageSquare,
  Play,
  Pause,
  SkipBack,
  SkipForward
} from 'lucide-react'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { ImageModal } from '@/components/ImageModal'
import { AskAIModal } from '@/components/AskAIModal'
import { api } from '@/lib/api'
import { formatTime, formatDate } from '@/lib/utils'
import { toast } from '@/stores/toast'

interface Frame {
  id?: string
  time: string
  img_url: string
  thumbnail_url: string | null
  context: string | null
  activity_type: string | null
}

export default function TimelinePage() {
  const [frames, setFrames] = useState<Frame[]>([])
  const [loading, setLoading] = useState(true)
  const [currentIndex, setCurrentIndex] = useState(0)
  const [selectedDate, setSelectedDate] = useState(new Date())
  const [isPlaying, setIsPlaying] = useState(false)
  const [playbackSpeed, setPlaybackSpeed] = useState(1000) // 1秒/帧
  
  // 模态框状态
  const [showImageModal, setShowImageModal] = useState(false)
  const [showAIModal, setShowAIModal] = useState(false)
  
  useEffect(() => {
    loadFrames()
  }, [selectedDate])
  
  // 自动播放
  useEffect(() => {
    if (!isPlaying || frames.length === 0) return
    
    const interval = setInterval(() => {
      setCurrentIndex((prev) => {
        if (prev >= frames.length - 1) {
          setIsPlaying(false)
          return prev
        }
        return prev + 1
      })
    }, playbackSpeed)
    
    return () => clearInterval(interval)
  }, [isPlaying, frames.length, playbackSpeed])
  
  const loadFrames = async () => {
    setLoading(true)
    try {
      const start = new Date(selectedDate)
      start.setHours(0, 0, 0, 0)
      const end = new Date(selectedDate)
      end.setHours(23, 59, 59, 999)
      
      const response = await api.get('/timeline/frames', {
        params: {
          start_time: start.toISOString(),
          end_time: end.toISOString(),
          limit: 500
        }
      })
      setFrames(response.data.frames)
      setCurrentIndex(0)
    } catch (error) {
      console.error('Failed to load frames:', error)
      toast.error('加载时间轴失败')
    } finally {
      setLoading(false)
    }
  }
  
  const handlePrev = () => {
    setCurrentIndex((prev) => Math.max(0, prev - 1))
  }
  
  const handleNext = () => {
    setCurrentIndex((prev) => Math.min(frames.length - 1, prev + 1))
  }
  
  const handleSkipBack = () => {
    setCurrentIndex((prev) => Math.max(0, prev - 10))
  }
  
  const handleSkipForward = () => {
    setCurrentIndex((prev) => Math.min(frames.length - 1, prev + 10))
  }
  
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') handlePrev()
    if (e.key === 'ArrowRight') handleNext()
    if (e.key === ' ') {
      e.preventDefault()
      setIsPlaying(!isPlaying)
    }
  }
  
  const handleDeleteFrame = async () => {
    if (!currentFrame?.id) {
      toast.error('无法删除此帧')
      return
    }
    
    if (!confirm('确定要删除这一帧吗？此操作不可撤销。')) return
    
    try {
      await api.delete(`/timeline/frames/${currentFrame.id}`)
      toast.success('已删除')
      setFrames((prev) => prev.filter((_, i) => i !== currentIndex))
      if (currentIndex >= frames.length - 1) {
        setCurrentIndex(Math.max(0, currentIndex - 1))
      }
    } catch (error) {
      toast.error('删除失败')
    }
  }
  
  const currentFrame = frames[currentIndex]
  
  return (
    <div className="space-y-6" onKeyDown={handleKeyDown} tabIndex={0}>
      {/* 标题和日期选择 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">时间轴</h1>
          <p className="text-text-secondary">回溯你的屏幕历史</p>
        </div>
        <div className="flex items-center gap-4">
          <input
            type="date"
            value={selectedDate.toISOString().split('T')[0]}
            onChange={(e) => setSelectedDate(new Date(e.target.value))}
            className="px-4 py-2 rounded-xl bg-surface border border-white/10 text-text-primary"
          />
          <Button variant="secondary" icon={<Calendar className="w-4 h-4" />}>
            {formatDate(selectedDate)}
          </Button>
        </div>
      </div>
      
      {loading ? (
        <div className="flex items-center justify-center h-96">
          <div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" />
        </div>
      ) : frames.length === 0 ? (
        <Card className="text-center py-16">
          <p className="text-text-secondary mb-4">该日期没有记录</p>
          <p className="text-text-muted text-sm">请确保桌面客户端正在运行</p>
        </Card>
      ) : (
        <>
          {/* 主视图 */}
          <Card className="relative overflow-hidden">
            <div className="relative bg-black rounded-xl overflow-hidden" style={{ height: 'calc(100vh - 380px)', minHeight: '400px' }}>
              <AnimatePresence mode="wait">
                <motion.img
                  key={currentIndex}
                  src={currentFrame?.img_url || currentFrame?.thumbnail_url || ''}
                  alt="Screenshot"
                  className="w-full h-full object-contain cursor-pointer"
                  onClick={() => setShowImageModal(true)}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.2 }}
                />
              </AnimatePresence>
              
              {/* 导航按钮 */}
              <button
                onClick={handlePrev}
                disabled={currentIndex === 0}
                className="absolute left-4 top-1/2 -translate-y-1/2 p-3 rounded-full bg-black/50 text-white hover:bg-black/70 disabled:opacity-30 transition-all"
              >
                <ChevronLeft className="w-6 h-6" />
              </button>
              <button
                onClick={handleNext}
                disabled={currentIndex === frames.length - 1}
                className="absolute right-4 top-1/2 -translate-y-1/2 p-3 rounded-full bg-black/50 text-white hover:bg-black/70 disabled:opacity-30 transition-all"
              >
                <ChevronRight className="w-6 h-6" />
              </button>
              
              {/* 信息覆盖层 */}
              <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/80 to-transparent">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-white font-medium">
                      {formatTime(currentFrame?.time || '')}
                    </p>
                    <p className="text-white/70 text-sm">
                      {currentFrame?.context || '未知活动'}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button 
                      size="sm" 
                      variant="ghost" 
                      icon={<ZoomIn className="w-4 h-4" />}
                      onClick={() => setShowImageModal(true)}
                    >
                      放大
                    </Button>
                    <Button 
                      size="sm" 
                      variant="ghost" 
                      icon={<MessageSquare className="w-4 h-4" />}
                      onClick={() => setShowAIModal(true)}
                    >
                      询问 AI
                    </Button>
                    <Button 
                      size="sm" 
                      variant="ghost" 
                      icon={<Trash2 className="w-4 h-4" />}
                      onClick={handleDeleteFrame}
                      className="hover:text-danger"
                    >
                      删除
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          </Card>
          
          {/* 播放控制 */}
          <Card className="p-4">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <span className="text-sm text-text-secondary">
                  {currentIndex + 1} / {frames.length}
                </span>
                <span className="text-sm text-text-muted">|</span>
                <span className="text-sm text-text-muted">
                  空格: 播放/暂停 | ← →: 前后帧
                </span>
              </div>
              
              {/* 播放控制按钮 */}
              <div className="flex items-center gap-2">
                <button
                  onClick={handleSkipBack}
                  className="p-2 rounded-lg hover:bg-white/5 text-text-secondary hover:text-text-primary transition-colors"
                  title="后退10帧"
                >
                  <SkipBack className="w-5 h-5" />
                </button>
                <button
                  onClick={() => setIsPlaying(!isPlaying)}
                  className="p-3 rounded-xl bg-primary/10 hover:bg-primary/20 text-primary transition-colors"
                >
                  {isPlaying ? (
                    <Pause className="w-5 h-5" />
                  ) : (
                    <Play className="w-5 h-5" />
                  )}
                </button>
                <button
                  onClick={handleSkipForward}
                  className="p-2 rounded-lg hover:bg-white/5 text-text-secondary hover:text-text-primary transition-colors"
                  title="前进10帧"
                >
                  <SkipForward className="w-5 h-5" />
                </button>
                
                {/* 播放速度 */}
                <select
                  value={playbackSpeed}
                  onChange={(e) => setPlaybackSpeed(parseInt(e.target.value))}
                  className="ml-4 px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-text-primary text-sm"
                >
                  <option value={2000}>0.5x</option>
                  <option value={1000}>1x</option>
                  <option value={500}>2x</option>
                  <option value={250}>4x</option>
                </select>
              </div>
            </div>
            
            {/* 缩略图条 */}
            <div className="flex gap-2 overflow-x-auto py-2">
              {frames.map((frame, index) => (
                <button
                  key={index}
                  onClick={() => setCurrentIndex(index)}
                  className={`flex-shrink-0 w-20 h-12 rounded-lg overflow-hidden border-2 transition-all ${
                    index === currentIndex
                      ? 'border-primary shadow-glow'
                      : 'border-transparent opacity-60 hover:opacity-100'
                  }`}
                >
                  <img
                    src={frame.thumbnail_url || frame.img_url}
                    alt=""
                    className="w-full h-full object-cover"
                  />
                </button>
              ))}
            </div>
            
            {/* 时间刻度 */}
            <div className="relative h-2 bg-white/5 rounded-full mt-4">
              <div
                className="absolute h-full bg-primary rounded-full transition-all"
                style={{ width: `${((currentIndex + 1) / frames.length) * 100}%` }}
              />
              <input
                type="range"
                min={0}
                max={frames.length - 1}
                value={currentIndex}
                onChange={(e) => setCurrentIndex(parseInt(e.target.value))}
                className="absolute inset-0 w-full opacity-0 cursor-pointer"
              />
            </div>
          </Card>
        </>
      )}
      
      {/* 图片放大预览 */}
      <ImageModal
        isOpen={showImageModal}
        imageUrl={currentFrame?.img_url || ''}
        alt={currentFrame?.context || 'Screenshot'}
        onClose={() => setShowImageModal(false)}
      />
      
      {/* AI 询问对话框 */}
      <AskAIModal
        isOpen={showAIModal}
        onClose={() => setShowAIModal(false)}
        imageUrl={currentFrame?.thumbnail_url || currentFrame?.img_url}
        context={currentFrame?.context || undefined}
        timestamp={currentFrame?.time}
      />
    </div>
  )
}
