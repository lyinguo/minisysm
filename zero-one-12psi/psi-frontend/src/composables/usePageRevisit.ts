import { onActivated, onDeactivated } from 'vue'

/** 初次加载由页面的 onMounted 负责。恢复缓存时保留筛选和输入，重新查询业务数据。 */
export function usePageRevisit(refresh: () => unknown) {
  let suspended = false
  onDeactivated(() => { suspended = true })
  onActivated(() => {
    if (!suspended) return
    suspended = false
    return refresh()
  })
}
