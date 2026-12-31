import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import Icons from 'unplugin-icons/vite'
import svgLoader from 'vite-svg-loader'

// 本地https支持插件，插件启动的时候需要从Github下载文件，所以没有梯子可能无法正常工作
// import mkcert from 'vite-plugin-mkcert'

// https://vite.dev/config/
export default defineConfig({
  // 自动导入在 Vite 扫描之后生成。先预构建入口，避免首次打开业务页时整页重载。
  optimizeDeps: {
    include: [
      'element-plus/es', 'crypto-js',
      'echarts/core', 'echarts/charts', 'echarts/components', 'echarts/renderers'
    ]
  },
  server: {
    host: '0.0.0.0',
    port: 3000,
    open: true,
    // cpolar/ngrok 等穿透域名访问开发服时，Vite 6 默认会拦截未知 Host
    allowedHosts: ['.cpolar.top', '.cpolar.cn', 'localhost', '127.0.0.1'],
    // 穿透访问时用当前域名；本地直连仍走 localhost
    hmr: {
      protocol: 'ws',
      host: 'localhost',
      port: 3000
    },
    proxy: {
      '/api': {
        changeOrigin: true,
        //FIXME[TEST_CODE]:使用Apifox云MOCK,联调阶段需要修改成网关地址
        target: 'http://127.0.0.1:10001',
        rewrite: (path) => path.replace(/^\/api/, '')
      },
      '/captcha': {
        changeOrigin: true,
        //FIXME[TEST_CODE]:联调阶段需要修改成网关地址
        target: 'http://127.0.0.1:10001',
        rewrite: (path) => path.replace(/^\/captcha/, '')
      }
    }
  },
  build: {
    assetsDir: 'static',
    // 保留动态路由的分包边界，避免将 pnpm 下的所有依赖打进同一个首屏文件。
    chunkSizeWarningLimit: 1000
  },
  plugins: [
    //mkcert(),
    vue(),
    // main.ts 已全局导入 Element Plus 样式，无需按路由再次生成各组件的样式入口。
    AutoImport({
      resolvers: [ElementPlusResolver({ importStyle: false })]
    }),
    Components({
      // 示例页显式导入自己的表格，自动注册的 DataTable 由 common-bai 提供。
      globsExclude: ['src/components/datatable/DataTable.vue'],
      resolvers: [ElementPlusResolver({ importStyle: false })]
    }),
    // svg 组件化支持
    svgLoader(),
    // 自动按需加载图标
    Icons({
      compiler: 'vue3',
      scale: 1
    })
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  }
})
