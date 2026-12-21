import { onMounted, ref, type Ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CommonAPI, type TreeNode } from '@/apis/common/api'
import { usePageRevisit } from './usePageRevisit'

type Choice = { value: string; label: string }

export function useMasterOptions(kind: 'department' | 'category'): Ref<Choice[]> {
  const options = ref<Choice[]>([])
  async function load() {
    try {
      const nodes = kind === 'category'
        ? await CommonAPI.getProductCategoryTree()
        : await CommonAPI.getOrgStructureTree()
      const values: Choice[] = []
      function visit(items: TreeNode[], prefix = '') {
        for (const node of items) {
          const label = prefix + node.label
          if (node.id) values.push({ value: node.id, label })
          if (node.children) visit(node.children, label + ' / ')
        }
      }
      visit(nodes)
      options.value = values
    } catch {
      ElMessage.warning(kind === 'department' ? '组织加载失败，请刷新重试' : '商品类别加载失败，请刷新重试')
    }
  }
  onMounted(load)
  usePageRevisit(load)
  return options
}
