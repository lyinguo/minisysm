import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import './assets/main.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import '@/assets/lib.css' // 引入公用库CSS

import { ElLoading, ElMessage, ElMessageBox, provideGlobalConfig } from 'element-plus'

import 'element-plus/dist/index.css'
import './assets/workspace.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)

// Vite resolves components per page. Share just the locale and imperative services.
provideGlobalConfig({ locale: zhCn }, app, true)
app.use(ElLoading)
app.use(ElMessage)
app.use(ElMessageBox)

for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

// 安装http插件
import http from './plugins/http'
app.use(http, { router })

// 安装ElIcon
import icon from './plugins/icon'
app.use(icon)

// 全局注册 iconify 图标组件
import { IconifyIconOffline, IconifyIconOnline, FontIcon } from '@/components/ReIcon'
app.component('IconifyIconOffline', IconifyIconOffline)
app.component('IconifyIconOnline', IconifyIconOnline)
app.component('FontIcon', FontIcon)

// 所有插件安装和全局组件注册完成后再挂载
app.mount('#app')
