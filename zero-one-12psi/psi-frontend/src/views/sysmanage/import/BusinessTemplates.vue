<template>
  <section class="catalog" aria-label="业务模板">
    <p class="intro">每份 Excel 有两张表。先看第二张“填写示例”，再回到第一张，从第 2 行开始填。系统只读取第一张表。</p>
    <div class="catalog-search" role="search" aria-label="业务模板查询">
      <el-input v-model="keyword" clearable aria-label="搜索业务模板" :prefix-icon="Search"
        placeholder="按名称或用途搜索，如供应商、销售" />
      <el-button link type="primary" @click="keyword = ''">重置</el-button>
      <span role="status">共 {{ matches.length }} 份模板</span>
    </div>
    <el-empty v-if="!matches.length" description="没有匹配的业务模板，请更换关键词或重置" />
    <div v-else class="cards">
      <article v-for="item in matches" :key="item.path" :aria-label="item.name + '导入模板'">
        <header>
          <h3><el-icon><Document /></el-icon>{{ item.name }}导入模板</h3>
          <el-button link type="primary" @click="preview = item">查看填写示例</el-button>
        </header>
        <p>{{ item.effect }}</p>
        <div class="destination">导入位置　{{ item.name }}管理 → {{ item.entry }} → 导入数据</div>
        <footer>
          <el-button type="primary" :icon="Download" @click="downloadWorkbook(item)">下载模板</el-button>
          <el-button v-if="destinations.has(item.path)" @click="router.push(item.path)">去{{ item.name }}管理</el-button>
          <span v-else>当前账号没有该菜单</span>
        </footer>
      </article>
    </div>
    <p class="footnote">需要导入采购订单或采购单时，请到对应单据的报表页下载专用模板。上面的文件只用于基础资料。</p>
    <el-dialog :model-value="!!preview" :title="preview?.name + '填写示例'" width="600px" append-to-body
      @update:model-value="preview = undefined">
      <template v-if="preview">
        <p class="preview-tip">{{ preview.instructions }}</p>
        <table>
          <thead><tr><th>Excel 列名</th><th>填写要求</th><th>示例内容</th></tr></thead>
          <tbody>
            <tr v-for="key in preview.headers" :key="key">
              <td>{{ key }}</td>
              <td><strong v-if="preview.required.includes(key)">必填</strong><span v-else>选填</span></td>
              <td>{{ preview.example[key] ?? '可留空' }}</td>
            </tr>
          </tbody>
        </table>
      </template>
      <template #footer>
        <el-button @click="preview = undefined">关闭</el-button>
        <el-button v-if="preview" type="primary" :icon="Download" @click="downloadWorkbook(preview)">下载模板</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { Download, Document, Search } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'
import { templates, downloadWorkbook, type BusinessTemplate } from './businessTemplates'

const keyword = ref('')
const matches = computed(() => {
  const term = keyword.value.trim().toLowerCase()
  return templates.filter(item => `${item.name}导入模板 ${item.effect}`.toLowerCase().includes(term))
})
const preview = shallowRef<BusinessTemplate>()
const router = useRouter()
const user = useUserStore()
const destinations = computed(() => new Set(navigationEntries(user.menus, path => router.resolve(path).name !== 'NotFound')
  .map(entry => entry.path)))
</script>

<style scoped>
.catalog { container-type: inline-size; }
.catalog-search { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.catalog-search .el-input { width: min(100%, 320px); }
.cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
article {
  border: 1px solid #dfe6f1; border-radius: 10px; padding: 18px 20px;
  display: flex; flex-direction: column; align-items: stretch; gap: 10px;
}
header, h3, footer { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
header { justify-content: space-between; }
h3 { margin: 0; font-size: 16px; color: #20334f; }
h3 .el-icon { color: var(--el-color-primary); font-size: 20px; }
p { margin: 0; color: #3f536f; line-height: 1.65; font-size: 14px; }
.intro { padding: 10px 14px; border-radius: 7px; margin-bottom: 16px; background: #f1f6ff; color: #345380; }
.destination, .footnote, span { font-size: 13px; color: #61738d; line-height: 1.6; }
.destination { margin-top: auto; }
.footnote { margin-top: 14px; }
footer { margin-top: 4px; }
footer .el-button { margin: 0; }
.preview-tip { margin-bottom: 14px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; border-bottom: 1px solid #e6ebf1; padding: 8px; overflow-wrap: anywhere; }
th { background: #f5f7fc; }
strong { color: #a14e09; }
@container (max-width: 760px) {
  .cards { grid-template-columns: 1fr; gap: 10px; }
  article { padding: 14px; }
  footer .el-button { padding-inline: 9px; }
}
</style>
