<template>
  <div style="position: relative">
    <div class="verify-img-out">
      <div
        class="verify-img-panel"
        :style="{
          width: setSize.imgWidth,
          height: setSize.imgHeight,
          'background-size': setSize.imgWidth + ' ' + setSize.imgHeight,
          'margin-bottom': vSpace + 'px'
        }"
      >
        <div class="verify-refresh" style="z-index: 3" @click="refresh" v-show="showRefresh">
          <i class="iconfont icon-refresh"></i>
        </div>
        <button v-if="failed" type="button" class="retry-image" @click="refresh">重新加载验证码</button>
        <img v-else-if="pointBackImgBase"
          :src="'data:image/png;base64,' + pointBackImgBase"
          ref="canvas"
          alt=""
          style="width: 100%; height: 100%; display: block"
          @click="bindingClick ? canvasClick($event) : undefined"
        />

        <div
          v-for="(tempPoint, index) in tempPoints"
          :key="index"
          class="point-area"
          :style="{
            'background-color': '#1abd6c',
            color: '#fff',
            'z-index': 9999,
            width: '20px',
            height: '20px',
            'text-align': 'center',
            'line-height': '20px',
            'border-radius': '50%',
            position: 'absolute',
            top: parseInt(tempPoint.y - 10) + 'px',
            left: parseInt(tempPoint.x - 10) + 'px'
          }"
        >
          {{ index + 1 }}
        </div>
      </div>
    </div>
    <!-- 'height': this.barSize.height, -->
    <div
      class="verify-bar-area"
      :style="{
        width: setSize.imgWidth,
        color: this.barAreaColor,
        'border-color': this.barAreaBorderColor,
        'line-height': this.barSize.height
      }"
    >
      <span class="verify-msg">{{ text }}</span>
    </div>
  </div>
</template>
<script type="text/babel">
/**
 * VerifyPoints
 * @description 点选
 */
import { resetSize, _code_chars, _code_color1, _code_color2 } from '../utils/util'
import { aesEncrypt } from '../utils/ase'
import { reqGet, reqCheck } from './../api/index'
import {
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  nextTick,
  toRefs,
  getCurrentInstance
} from 'vue'
export default {
  name: 'VerifyPoints',
  props: {
    //弹出式pop，固定fixed
    mode: {
      type: String,
      default: 'fixed'
    },
    captchaType: {
      type: String
    },
    //间隔
    vSpace: {
      type: Number,
      default: 5
    },
    imgSize: {
      type: Object,
      default() {
        return {
          width: '310px',
          height: '155px'
        }
      }
    },
    barSize: {
      type: Object,
      default() {
        return {
          width: '310px',
          height: '40px'
        }
      }
    }
  },
  setup(props, context) {
    const { mode, captchaType, vSpace, imgSize, barSize } = toRefs(props)
    const { proxy } = getCurrentInstance()
    let secretKey = ref(''), //后端返回的ase加密秘钥
      checkNum = ref(3), //默认需要点击的字数
      fontPos = reactive([]), //选中的坐标信息
      checkPosArr = reactive([]), //用户点击的坐标
      num = ref(1), //点击的记数
      pointBackImgBase = ref(''), //后端获取到的背景图片
      poinTextList = reactive([]), //后端返回的点击字体顺序
      backToken = ref(''), //后端返回的token值
      setSize = reactive({
        imgHeight: 0,
        imgWidth: 0,
        barHeight: 0,
        barWidth: 0
      }),
      tempPoints = reactive([]),
      text = ref(''),
      barAreaColor = ref(undefined),
      barAreaBorderColor = ref(undefined),
      showRefresh = ref(true),
      bindingClick = ref(false),
      failed = ref(false)
    let revision = 0
    onBeforeUnmount(() => { revision++ })

    const init = () => {
      //加载页面
      fontPos.splice(0, fontPos.length)
      checkPosArr.splice(0, checkPosArr.length)
      num.value = 1
      getPicture()
      nextTick(() => {
        let { imgHeight, imgWidth, barHeight, barWidth } = resetSize(proxy)
        setSize.imgHeight = imgHeight
        setSize.imgWidth = imgWidth
        setSize.barHeight = barHeight
        setSize.barWidth = barWidth
        proxy.$parent.$emit('ready', proxy)
      })
    }
    onMounted(() => {
      // 禁止拖拽
      init()
      proxy.$el.onselectstart = function () {
        return false
      }
    })
    const canvas = ref(null)
    const canvasClick = (e) => {
      const current = revision
      checkPosArr.push(getMousePos(canvas, e))
      if (num.value == checkNum.value) {
        num.value = createPoint(getMousePos(canvas, e))
        //按比例转换坐标值
        let arr = pointTransform(checkPosArr, setSize)
        checkPosArr.length = 0
        checkPosArr.push(...arr)
        bindingClick.value = false
        setTimeout(() => {
          if (current !== revision) return
          // var flag = this.comparePos(this.fontPos, this.checkPosArr);
          //发送后端请求
          var captchaVerification = secretKey.value
            ? aesEncrypt(backToken.value + '---' + JSON.stringify(checkPosArr), secretKey.value)
            : backToken.value + '---' + JSON.stringify(checkPosArr)
          let data = {
            captchaType: captchaType.value,
            pointJson: secretKey.value
              ? aesEncrypt(JSON.stringify(checkPosArr), secretKey.value)
              : JSON.stringify(checkPosArr),
            token: backToken.value
          }
          reqCheck(data).then((res) => {
            if (current !== revision) return
            res = res.data
            if (res.repCode === '0000') {
              barAreaColor.value = '#4cae4c'
              barAreaBorderColor.value = '#5cb85c'
              text.value = '验证成功'
              bindingClick.value = false
              if (mode.value == 'pop') {
                setTimeout(() => {
                  if (current === revision) proxy.$parent.clickShow = false
                }, 1500)
              }
              proxy.$parent.$emit('success', { captchaVerification })
            } else {
              proxy.$parent.$emit('error', proxy)
              barAreaColor.value = '#d9534f'
              barAreaBorderColor.value = '#d9534f'
              text.value = '验证失败'
              setTimeout(() => {
                if (current === revision) refresh()
              }, 700)
            }
          }).catch(() => {
            if (current === revision) requestFailed()
          })
        }, 400)
      }
      if (num.value < checkNum.value) {
        num.value = createPoint(getMousePos(canvas, e))
      }
    }
    //获取坐标
    const getMousePos = function (obj, e) {
      let x = e.offsetX
      let y = e.offsetY
      return { x, y }
    }
    //创建坐标点
    const createPoint = function (pos) {
      tempPoints.push(Object.assign({}, pos))
      return num.value + 1
    }
    const refresh = function () {
      tempPoints.splice(0, tempPoints.length)
      barAreaColor.value = '#000'
      barAreaBorderColor.value = '#ddd'
      bindingClick.value = true
      fontPos.splice(0, fontPos.length)
      checkPosArr.splice(0, checkPosArr.length)
      num.value = 1
      getPicture()
      showRefresh.value = true
    }
    function requestFailed() {
      bindingClick.value = false
      failed.value = true
      text.value = '验证服务暂时不可用，请重新加载'
    }
    async function getPicture() {
      const current = ++revision
      failed.value = false
      bindingClick.value = false
      pointBackImgBase.value = ''
      text.value = '正在加载验证码…'
      try {
        const { data: res } = await reqGet({ captchaType: captchaType.value })
        if (current !== revision) return
        const image = res?.repData
        if (res?.repCode !== '0000' || !image?.originalImageBase64 || !image.token || !image.wordList?.length) {
          requestFailed()
          return
        }
        pointBackImgBase.value = image.originalImageBase64
        backToken.value = image.token
        secretKey.value = image.secretKey
        poinTextList.splice(0, poinTextList.length, ...image.wordList)
        text.value = '请依次点击【' + poinTextList.join(',') + '】'
        bindingClick.value = true
      } catch {
        if (current === revision) requestFailed()
      }
    }
    //坐标转换函数
    const pointTransform = function (pointArr, imgSize) {
      var newPointArr = pointArr.map((p) => {
        let x = Math.round((310 * p.x) / parseInt(imgSize.imgWidth))
        let y = Math.round((155 * p.y) / parseInt(imgSize.imgHeight))
        return { x, y }
      })
      return newPointArr
    }
    return {
      secretKey,
      checkNum,
      fontPos,
      checkPosArr,
      num,
      pointBackImgBase,
      poinTextList,
      backToken,
      setSize,
      tempPoints,
      text,
      barAreaColor,
      barAreaBorderColor,
      showRefresh,
      failed,
      bindingClick,
      init,
      canvas,
      canvasClick,
      getMousePos,
      createPoint,
      refresh,
      getPicture,
      pointTransform
    }
  }
}
</script>

<style scoped>
.retry-image {
  width: 100%;
  height: 100%;
  background: var(--el-fill-color-light);
  border: 1px dashed var(--el-border-color);
  color: var(--el-color-primary);
  cursor: pointer;
}
</style>
