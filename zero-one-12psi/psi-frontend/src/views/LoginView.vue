<!-- 登录页面 -->
<template>
  <div class="login-container">
    <section class="login-banner">
      <div class="brand"><BrandMark />库存与销售管理系统</div>
      <div class="login-copy">
        <h1>从入库到销售</h1>
        <p>管理采购、库存与销售，随时核对每笔收付款。</p>
      </div>
      <LogisticsArt class="login-art" />
    </section>

    <div class="login-form-wrapper">
      <el-result
        v-if="workspaceFailed"
        icon="error"
        title="工作台加载失败"
        sub-title="登录已成功。请检查网络或等待服务恢复后重试。"
      >
        <template #extra>
          <el-button type="primary" @click="reloadWorkspace">重新加载工作台</el-button>
        </template>
      </el-result>
      <div v-else class="login-form-container">
        <div class="form-header">
          <h2 class="form-title">欢迎登录</h2>
          <p class="form-subtitle">请输入您的账号和密码</p>
        </div>

        <el-form
          ref="loginFormRef"
          :model="formData"
          :rules="rules"
          class="login-form"
          size="large"
          label-position="top"
        >
          <el-form-item prop="username" label="账号">
            <el-input
              v-model="formData.username"
              placeholder="请输入账号"
              autocomplete="username"
              clearable
              @keyup.enter="submitForm"
            >
              <template #prefix>
                <el-icon>
                  <User />
                </el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item prop="password" label="密码">
            <el-input
              v-model="formData.password"
              type="password"
              placeholder="请输入密码"
              autocomplete="current-password"
              show-password
              clearable
              @keyup.enter="submitForm"
            >
              <template #prefix>
                <el-icon>
                  <Lock />
                </el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item class="remember">
            <el-checkbox v-model="rememberMe" label="记住账号" />
          </el-form-item>

          <el-form-item>
            <el-button type="primary" class="login-button" :loading="loading" @click="submitForm">
              <span v-if="!loading">登录</span>
              <span v-else>登录中...</span>
            </el-button>
          </el-form-item>
        </el-form>

        <!-- 底部信息 -->
        <div class="form-footer">
          <p class="copyright">© {{ new Date().getFullYear() }} 库存与销售管理系统</p>
        </div>
      </div>
    </div>

    <!-- 验证码组件 -->
    <Verify
      mode="pop"
      :captchaType="captchaType"
      :imgSize="{ width: '400px', height: '200px' }"
      ref="verify"
      @success="handleSuccess"
    ></Verify>
  </div>
</template>

<script setup lang="ts">
import Verify from '@/components/verifition/Verify.vue'
import { ref, reactive, onMounted } from 'vue'
import { login } from '@/apis/login/index'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useRouter } from 'vue-router'
import { resetWorkspace } from '@/stores/resetWorkspace'
import { User, Lock } from '@element-plus/icons-vue'
import BrandMark from '@/components/workspace/BrandMark.vue'
import LogisticsArt from '@/components/workspace/LogisticsArt.vue'

// 是否启用验证码
const enableVerify = ref(!import.meta.env.DEV)

// 加载状态
const loading = ref(false)
const workspaceFailed = ref(false)

// 记住账号
const rememberMe = ref(false)

// 获取router对象
const $router = useRouter()

async function openWorkspace() {
  try {
    const failure = await $router.push('/dashboard')
    if (!failure && $router.currentRoute.value.name === 'Dashboard') {
      ElMessage.success('登录成功，欢迎回来！')
    }
  } catch {
    workspaceFailed.value = true
  } finally {
    loading.value = false
  }
}

function reloadWorkspace() {
  // 浏览器可能缓存了模块加载失败的结果。重新加载后路由守卫会复用现有登录状态。
  window.location.reload()
}

// 表单引用
const loginFormRef = ref<FormInstance>()

// 定义登录数据对象
const formData = reactive({
  username: '',
  password: ''
})

// 表单验证规则
const rules = reactive<FormRules>({
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 3, message: '密码长度不能少于3位', trigger: 'blur' }
  ]
})

/**
 * 执行登录
 * @param code 验证码字符串
 */
function doLogin(code: string) {
  loading.value = true
  // 发送登录请求
  login(
    {
      ...formData,
      code: code
    },
    () => {
      // 记住账号处理
      if (rememberMe.value) {
        localStorage.setItem('rememberedUsername', formData.username)
      } else {
        localStorage.removeItem('rememberedUsername')
      }
      resetWorkspace()
      void openWorkspace()
    },
    (error) => {
      loading.value = false
      // 开发环境下输出详细错误信息
      if (import.meta.env.DEV) {
        console.error('[登录失败] 错误详情:', error)
      }
      // 根据错误类型显示不同的错误提示
      let errorMessage = '账号或密码错误，请重新输入'
      if (error && typeof error === 'object') {
        if ('message' in error && error.message) {
          errorMessage = error.message as string
        } else if (
          'data' in error &&
          error.data &&
          typeof error.data === 'object' &&
          'message' in error.data
        ) {
          errorMessage = (error.data as any).message
        }
      } else if (typeof error === 'string') {
        errorMessage = error
      }
      ElMessage.error(errorMessage)
    }
  )
}

// 定义登录提交函数
async function submitForm() {
  if (loading.value || workspaceFailed.value || !loginFormRef.value) return

  // 验证表单
  await loginFormRef.value.validate((valid) => {
    if (valid) {
      // 是否启用验证码
      if (!enableVerify.value) {
        doLogin('')
        return
      }
      // 弹出验证码框
      useVerify('clickWord')
    }
  })
}

// 验证码组件引用
const verify = ref<InstanceType<typeof Verify> | null>(null)

// 验证码类型
const captchaType = ref('')

/**
 * 弹出验证码框
 * @param type 验证码类型 blockPuzzle滑块验证 clickWord点击文字验证
 */
function useVerify(type: string) {
  captchaType.value = type
  if (verify.value) verify.value.show()
}

/**
 * 验证码验证通过执行登录二次验证逻辑
 * @param res 验证通过信息
 */
function handleSuccess(res: { captchaVerification: string }) {
  doLogin(res.captchaVerification)
}

// 组件挂载时恢复记住的用户名
onMounted(() => {
  const rememberedUsername = localStorage.getItem('rememberedUsername')
  if (rememberedUsername) {
    formData.username = rememberedUsername
    rememberMe.value = true
  }
})
</script>

<style scoped>
.login-container {
  min-height: 100dvh;
  display: grid;
  grid-template-columns: 55fr 45fr;
  background: white;
  color: var(--psi-ink);
}
.login-banner {
  background:
    radial-gradient(ellipse at 70% 65%, #ceefe8, transparent 60%),
    linear-gradient(138deg, #f3fbf9, #e1f4ef 60%, #c4e9e3);
  position: relative;
  display: grid;
  align-content: center;
  gap: clamp(12px, 3vh, 36px);
  padding: 92px 6% 48px;
  overflow: hidden;
}
.brand {
  position: absolute;
  top: 40px;
  left: 8%;
  display: flex;
  gap: 12px;
  align-items: center;
  font-weight: 650;
  font-size: 18px;
}
.brand svg {
  width: 36px;
}
.login-copy {
  margin-left: 9%;
}
.login-copy h1 {
  font-size: clamp(29px, 3vw, 52px);
  line-height: 1.4;
  letter-spacing: 0.04em;
  font-weight: 700;
}
.login-copy p {
  margin-top: 12px;
  color: #426660;
  font-size: clamp(14px, 1.09vw, 18px);
}
.login-art {
  width: 100%;
  max-width: 830px;
  margin: 0 auto;
}
.login-form-wrapper {
  display: grid;
  place-items: center;
  min-width: 0;
  padding: 56px 32px;
}
.login-form-container {
  width: min(374px, 100%);
}
.form-title {
  font-size: 32px;
  font-weight: 680;
  letter-spacing: 0.02em;
}
.form-subtitle {
  margin: 7px 0 34px;
  color: var(--psi-muted);
  font-size: 14px;
}
.login-form :deep(.el-form-item__label) {
  font-size: 14px;
  margin-bottom: 7px;
  font-weight: 550;
}
.login-form :deep(.el-form-item__label:before) {
  display: none;
}
.login-form :deep(.el-input__wrapper) {
  min-height: 48px;
  border-radius: 9px;
  padding: 0 15px;
}
.login-form :deep(.el-input__prefix) {
  font-size: 18px;
  color: #7e939d;
}
.login-form :deep(.el-checkbox__label) {
  font-size: 14px;
}
.remember {
  margin-top: -8px;
  margin-bottom: 18px;
}
.login-button {
  width: 100%;
  height: 48px;
  border-radius: 9px;
  font-size: 16px;
  box-shadow: 0 5px 14px #08776825;
}
.login-button span {
  font-weight: 600;
}
.copyright {
  font-size: 12px;
  color: #72818b;
  text-align: center;
  margin-top: 56px;
}
@media (max-width: 1000px) {
  .login-container {
    grid-template-columns: 1fr 1fr;
  }
  .login-copy {
    margin-left: 3%;
  }
}
@media (max-width: 760px) {
  .login-container {
    display: flex;
    flex-direction: column;
  }
  .login-banner {
    display: flex;
    align-items: center;
    padding: 0 24px;
    min-height: 124px;
  }
  .brand {
    position: relative;
    left: auto;
    top: auto;
    font-size: 17px;
  }
  .login-art {
    position: absolute;
    width: 190px;
    right: -12px;
    bottom: 0;
  }
  .login-copy {
    display: none;
  }
  .login-form-wrapper {
    padding: 42px 26px;
    flex: 1;
  }
  .form-title {
    font-size: 28px;
  }
  .copyright {
    margin-top: 36px;
  }
}
@media (max-width: 420px) {
  .login-art {
    width: 142px;
    right: -10px;
  }
}
@media (max-width: 355px) {
  .login-art {
    width: 100px;
  }
}
</style>
