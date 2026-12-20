import { inject, onBeforeUnmount, onDeactivated, watch, type Ref } from 'vue'
import { routerKey } from 'vue-router'
import { usePageRevisit } from './usePageRevisit'

/** 切回时保留筛选、页码和滚动位置，操作对象和单据版本必须重新读取。 */
export function useDocumentList(
  visible: Ref<boolean>,
  reload: () => unknown,
  release: () => void,
  target?: 'order' | 'sale' | 'receipt'
) {
  const router = inject(routerKey, undefined)
  const path = router?.currentRoute.value.path
  usePageRevisit(reload)
  onBeforeUnmount(release)
  onDeactivated(() => {
    visible.value = false
    release()
  })
  // 在详情内点“关闭”时消耗定位参数。保留单号筛选，切换标签后不再弹出已关闭的单据。
  if (router && path && target) {
    watch(visible, open => {
      const current = router.currentRoute.value
      if (open || current.path !== path || !current.query[target]) return
      const query = { ...current.query }
      delete query[target]
      void router.replace({ path, query, hash: current.hash })
    })
  }
}
