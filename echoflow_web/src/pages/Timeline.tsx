import { useState, useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  ChevronLeft, 
  ChevronRight, 
  Calendar,
  ZoomIn,
  Trash2,
  MessageSquare
} from 'lucide-react'
import { Card } from '@/components/Card'
import { Button } from '@/components/Button'
import { api } from '@/lib/api'
import { formatTime, formatDate } from '@/lib/utils'

interface Frame {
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
  
  useEffect(() => {
    loadFrames()
  }, [selectedDate])
  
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
  
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') handlePrev()
    if (e.key === 'ArrowRight') handleNext()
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
          <p className="text-text-secondary">该日期没有记录</p>
        </Card>
      ) : (
        <>
          {/* 主视图 */}
          <Card className="relative overflow-hidden">
            <div className="aspect-video bg-black rounded-xl overflow-hidden relative">
              <AnimatePresence mode="wait">
                <motion.img
                  key={currentIndex}
                  src={currentFrame?.img_url || currentFrame?.thumbnail_url || ''}
                  alt="Screenshot"
                  className="w-full h-full object-contain"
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
                    <Button size="sm" variant="ghost" icon={<ZoomIn className="w-4 h-4" />}>
                      放大
                    </Button>
                    <Button size="sm" variant="ghost" icon={<MessageSquare className="w-4 h-4" />}>
                      询问 AI
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          </Card>
          
          {/* 时间轴条 */}
          <Card className="p-4">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-sm text-text-secondary">
                {currentIndex + 1} / {frames.length}
              </span>
              <span className="text-sm text-text-secondary">|</span>
              <span className="text-sm text-text-secondary">
                使用 ← → 键导航
              </span>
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
    </div>
  )
}

