import { motion } from 'framer-motion'
import { Monitor, Apple, Download as DownloadIcon } from 'lucide-react'
import { Button } from '@/components/Button'

// 版本信息 - 与 package.json 保持同步
const APP_VERSION = '1.0.0'

interface DownloadOption {
  platform: string
  icon: React.ReactNode
  title: string
  description: string
  filename: string
  disabled?: boolean
}

const downloadOptions: DownloadOption[] = [
  {
    platform: 'mac',
    icon: <Apple className="w-8 h-8" />,
    title: 'macOS',
    description: 'macOS 10.13 或更高版本',
    filename: `EchoFlow-${APP_VERSION}.dmg`,
  },
  {
    platform: 'mac-arm',
    icon: <Apple className="w-8 h-8" />,
    title: 'macOS (Apple Silicon)',
    description: 'M1/M2/M3 芯片 Mac',
    filename: `EchoFlow-${APP_VERSION}-arm64.dmg`,
  },
  {
    platform: 'win',
    icon: <Monitor className="w-8 h-8" />,
    title: 'Windows',
    description: 'Windows 10 或更高版本',
    filename: `EchoFlow-Setup-${APP_VERSION}.exe`,
  },
]

export default function DownloadPage() {
  const handleDownload = (filename: string) => {
    // 下载文件从 /downloads/ 目录
    window.open(`/downloads/${filename}`, '_blank')
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-background via-background to-primary/5">
      {/* 背景装饰 */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-20 left-10 w-72 h-72 bg-primary/10 rounded-full blur-3xl" />
        <div className="absolute bottom-20 right-10 w-96 h-96 bg-purple-600/10 rounded-full blur-3xl" />
      </div>

      <div className="relative z-10 container mx-auto px-4 py-16">
        {/* 头部 */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center mb-16"
        >
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary/10 text-primary text-sm font-medium mb-6">
            <span className="w-2 h-2 rounded-full bg-primary animate-pulse" />
            v{APP_VERSION} 现已发布
          </div>
          
          <h1 className="text-4xl md:text-5xl font-bold text-text-primary mb-4">
            下载 EchoFlow 客户端
          </h1>
          
          <p className="text-lg text-text-secondary max-w-2xl mx-auto">
            智能屏幕记录与分析工具，帮助你回溯工作历史、生成 AI 日报。
            选择适合你操作系统的版本开始使用。
          </p>
        </motion.div>

        {/* 下载选项 */}
        <div className="grid md:grid-cols-3 gap-6 max-w-4xl mx-auto mb-16">
          {downloadOptions.map((option, index) => (
            <motion.div
              key={option.platform}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.1 }}
              className="group"
            >
              <div className="h-full p-6 rounded-2xl bg-surface/50 backdrop-blur-xl border border-white/10 hover:border-primary/50 transition-all duration-300 hover:shadow-lg hover:shadow-primary/10">
                <div className="flex flex-col items-center text-center">
                  <div className="p-4 rounded-2xl bg-primary/10 text-primary mb-4 group-hover:scale-110 transition-transform">
                    {option.icon}
                  </div>
                  
                  <h3 className="text-xl font-semibold text-text-primary mb-2">
                    {option.title}
                  </h3>
                  
                  <p className="text-sm text-text-secondary mb-6">
                    {option.description}
                  </p>
                  
                  <Button
                    variant="primary"
                    icon={<DownloadIcon className="w-4 h-4" />}
                    onClick={() => handleDownload(option.filename)}
                    disabled={option.disabled}
                    className="w-full"
                  >
                    {option.disabled ? '即将推出' : '下载'}
                  </Button>
                  
                  <span className="text-xs text-text-muted mt-3">
                    {option.filename}
                  </span>
                </div>
              </div>
            </motion.div>
          ))}
        </div>

        {/* 功能亮点 */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
          className="max-w-3xl mx-auto"
        >
          <h2 className="text-2xl font-semibold text-text-primary text-center mb-8">
            核心功能
          </h2>
          
          <div className="grid md:grid-cols-2 gap-4">
            {[
              { title: '智能屏幕录制', desc: '后台静默运行，智能捕获关键画面' },
              { title: '隐私保护', desc: '应用黑名单、网站黑名单、一键隐私模式' },
              { title: 'AI 语义搜索', desc: '自然语言搜索历史操作，支持多轮对话' },
              { title: '智能日报', desc: 'AI 自动分析生成工作日报' },
            ].map((feature, index) => (
              <div
                key={index}
                className="flex items-start gap-3 p-4 rounded-xl bg-surface/30 border border-white/5"
              >
                <div className="w-2 h-2 rounded-full bg-primary mt-2 flex-shrink-0" />
                <div>
                  <h4 className="font-medium text-text-primary">{feature.title}</h4>
                  <p className="text-sm text-text-secondary">{feature.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </motion.div>

        {/* 使用说明 */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.5 }}
          className="max-w-2xl mx-auto mt-16 p-6 rounded-2xl bg-surface/30 border border-white/5"
        >
          <h3 className="font-semibold text-text-primary mb-4">安装说明</h3>
          <ol className="space-y-2 text-sm text-text-secondary">
            <li className="flex gap-2">
              <span className="text-primary font-medium">1.</span>
              下载适合你操作系统的安装包
            </li>
            <li className="flex gap-2">
              <span className="text-primary font-medium">2.</span>
              macOS: 双击 .dmg 文件，将应用拖入 Applications 文件夹
            </li>
            <li className="flex gap-2">
              <span className="text-primary font-medium">3.</span>
              Windows: 双击 .exe 文件，按提示完成安装
            </li>
            <li className="flex gap-2">
              <span className="text-primary font-medium">4.</span>
              启动应用，使用你的账号登录即可开始使用
            </li>
          </ol>
        </motion.div>

        {/* 底部链接 */}
        <div className="text-center mt-12 text-text-secondary text-sm">
          已有账号？
          <a href="/login" className="text-primary hover:underline ml-1">
            登录使用 Web 版
          </a>
        </div>
      </div>
    </div>
  )
}
