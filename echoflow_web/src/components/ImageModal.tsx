import { motion, AnimatePresence } from 'framer-motion'
import { X, ZoomIn, ZoomOut, Download } from 'lucide-react'
import { useState } from 'react'

interface ImageModalProps {
  isOpen: boolean
  imageUrl: string
  alt?: string
  onClose: () => void
}

export function ImageModal({ isOpen, imageUrl, alt, onClose }: ImageModalProps) {
  const [scale, setScale] = useState(1)
  
  const handleZoomIn = () => setScale((s) => Math.min(s + 0.25, 3))
  const handleZoomOut = () => setScale((s) => Math.max(s - 0.25, 0.5))
  
  const handleDownload = () => {
    const link = document.createElement('a')
    link.href = imageUrl
    link.download = `echoflow-screenshot-${Date.now()}.png`
    link.click()
  }
  
  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 backdrop-blur-sm"
          onClick={onClose}
        >
          {/* 工具栏 */}
          <div className="absolute top-6 right-6 flex gap-2 z-10">
            <button
              onClick={(e) => { e.stopPropagation(); handleZoomOut() }}
              className="p-3 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-colors"
              title="缩小"
            >
              <ZoomOut className="w-5 h-5" />
            </button>
            <button
              onClick={(e) => { e.stopPropagation(); handleZoomIn() }}
              className="p-3 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-colors"
              title="放大"
            >
              <ZoomIn className="w-5 h-5" />
            </button>
            <button
              onClick={(e) => { e.stopPropagation(); handleDownload() }}
              className="p-3 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-colors"
              title="下载"
            >
              <Download className="w-5 h-5" />
            </button>
            <button
              onClick={onClose}
              className="p-3 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-colors"
              title="关闭"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
          
          {/* 缩放提示 */}
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 px-4 py-2 rounded-full bg-white/10 text-white text-sm">
            {Math.round(scale * 100)}%
          </div>
          
          {/* 图片 */}
          <motion.img
            src={imageUrl}
            alt={alt || 'Screenshot'}
            className="max-w-[90vw] max-h-[85vh] object-contain rounded-xl"
            style={{ transform: `scale(${scale})` }}
            onClick={(e) => e.stopPropagation()}
            initial={{ scale: 0.9 }}
            animate={{ scale }}
            transition={{ type: 'spring', damping: 20 }}
          />
        </motion.div>
      )}
    </AnimatePresence>
  )
}

