import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  root: 'src/renderer',
  base: './',
  build: {
    outDir: '../../dist/renderer',
    emptyOutDir: false,  // 避免删除 dist/main，改由 clean 脚本统一清理
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src/renderer'),
    },
  },
  server: {
    fs: {
      // 防止 Vite 扫描 main 进程编译产物
      deny: ['**/dist/main/**'],
    },
  },
})

