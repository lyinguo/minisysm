<template>
  <div class="sys area">
    <!-- 操作栏 -->
    <div class="operation-bar">
      <div class="operation-left">
        <!-- 搜索条件 -->
        <GoodSearch
          :modelValue="searchFormData"
          :default-days="0"
          :config="searchConfig"
          @update:modelValue="handleSearchFormUpdate"
          @search="handleGoodSearch"
          ref="goodSearchRef"
        />
      </div>

      <div class="operation-right">
        <el-button type="primary" :loading="exporting" @click="handleExport" class="action-btn">
          <el-icon><Download /></el-icon>
          导出
        </el-button>
        <el-button type="info" @click="handleRefresh" class="action-btn">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <TrackingApprovalFilter :scope="approvalScope" action="出库" @change="handleApprovalChange" />

    <!-- 报表数据 -->
    <div class="table-container">
      <el-table
        v-if="tableAlive"
        :key="isProductSort ? 'goods' : 'documents'"
        :data="currentPageData"
        style="width: 100%"
        row-key="id"
        :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
        v-loading="loading"
        :default-expand-all="false"
        border
        class="grid-table"
      >
        <!-- 按商品分组 -->
        <template v-if="isProductSort">
          <!-- 商品名称 -->
          <el-table-column prop="productName" label="商品名称" width="150">
            <template #default="scope">
              <span class="parent-row">
                {{ scope.row.productName }}
              </span>
            </template>
          </el-table-column>

          <!-- 辅助属性 -->
          <el-table-column prop="auxiliaryAttr" label="辅助属性" width="120">
            <template #default="scope">
              <span class="parent-row">
                {{ scope.row.auxiliaryAttr }}
              </span>
            </template>
          </el-table-column>

          <!-- 仓库 -->
          <el-table-column prop="warehouse" label="仓库" width="120">
            <template #default="scope">
              <span class="parent-row">
                {{ scope.row.warehouse }}
              </span>
            </template>
          </el-table-column>

          <!-- 所属组织 -->
          <el-table-column prop="orgName" label="所属组织" width="120" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getOrgSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.orgName }}
              </span>
            </template>
          </el-table-column>

          <!-- 客户 -->
          <el-table-column prop="customerName" label="客户" width="150">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getCustomerSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.customerName }}
              </span>
            </template>
          </el-table-column>

          <!-- 单据时间 -->
          <el-table-column prop="orderDate" label="单据时间" width="120" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getDateRange(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.orderDate }}
              </span>
            </template>
          </el-table-column>

          <!-- 单据编号 -->
          <el-table-column prop="approval" label="审核状态" width="110" align="center">
            <template #default="{ row }">
              <el-tag :type="row.approval === '已审核' ? 'success' : 'warning'" effect="plain">
                {{ row.approval }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="orderNo" label="单据编号" width="150">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getOrderNoSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.orderNo }}
              </span>
            </template>
          </el-table-column>

          <!-- 单位 -->
          <el-table-column prop="unit" label="单位" width="80" align="center">
            <template #default="scope">
              <span v-if="scope.row.isChild">
                {{ scope.row.unit }}
              </span>
              <span v-else>-</span>
            </template>
          </el-table-column>

          <!-- 单价 -->
          <el-table-column prop="unitPrice" label="单价" width="100" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getAverageUnitPrice(scope.row) }}
              </span>
              <span v-else>
                {{ calculateUnitPrice(scope.row) }}
              </span>
            </template>
          </el-table-column>

          <!-- 数量 -->
          <el-table-column prop="quantity" label="数量" width="100" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalQuantity(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.quantity }}
              </span>
            </template>
          </el-table-column>

          <!-- 金额 -->
          <el-table-column prop="amount" label="金额" width="120" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalAmount(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.amount }}
              </span>
            </template>
          </el-table-column>

          <!-- 出库状态 -->
          <el-table-column prop="storageStatus" label="出库状态" width="100" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getStorageStatusSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.storageStatus }}
              </span>
            </template>
          </el-table-column>

          <!-- 未出库数量 -->
          <el-table-column prop="unstockedQuantity" label="未出库数量" width="120" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalUnstockedQuantity(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.unstockedQuantity }}
              </span>
            </template>
          </el-table-column>

          <!-- 未出库金额 -->
          <el-table-column prop="unstockedAmount" label="未出库金额" width="120" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalUnstockedAmount(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.unstockedAmount }}
              </span>
            </template>
          </el-table-column>

          <!-- 到货日期 -->
          <el-table-column prop="arrivalDate" label="到货日期" width="120" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getArrivalDateRange(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.arrivalDate }}
              </span>
            </template>
          </el-table-column>

          <!-- 备注信息 -->
          <el-table-column prop="remark" label="备注信息" min-width="150">
            <template #default="scope">
              <span v-if="scope.row.isChild">
                {{ scope.row.remark }}
              </span>
              <span v-else>-</span>
            </template>
          </el-table-column>
        </template>

        <!-- 按单据分组 -->
        <template v-else>
          <!-- 所属组织 -->
          <el-table-column prop="orgName" label="所属组织" width="120" align="center">
            <template #default="scope">
              <span class="parent-row">
                {{ scope.row.orgName }}
              </span>
            </template>
          </el-table-column>

          <!-- 客户 -->
          <el-table-column prop="customerName" label="客户" width="150">
            <template #default="scope">
              <span class="parent-row">
                {{ scope.row.customerName }}
              </span>
            </template>
          </el-table-column>

          <!-- 分组行显示日期范围，明细行显示单据日期 -->
          <el-table-column prop="orderDate" label="单据时间" width="120" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getDateRange(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.orderDate }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="approval" label="审核状态" width="110" align="center">
            <template #default="{ row }">
              <el-tag :type="row.approval === '已审核' ? 'success' : 'warning'" effect="plain">
                {{ row.approval }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="orderNo" label="单据编号" width="150">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getOrderNoSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.orderNo }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="productName" label="商品名称" width="150">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getProductSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.productName }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="auxiliaryAttr" label="辅助属性" width="120">
            <template #default="scope">
              <span v-if="scope.row.isChild">
                {{ scope.row.auxiliaryAttr }}
              </span>
              <span v-else>-</span>
            </template>
          </el-table-column>

          <el-table-column prop="warehouse" label="仓库" width="120">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getWarehouseSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.warehouse }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="unit" label="单位" width="80" align="center">
            <template #default="scope">
              <span v-if="scope.row.isChild">
                {{ scope.row.unit }}
              </span>
              <span v-else>-</span>
            </template>
          </el-table-column>

          <el-table-column prop="quantity" label="数量" width="100" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalQuantity(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.quantity }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="amount" label="金额" width="120" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalAmount(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.amount }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="storageStatus" label="出库状态" width="100" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getStorageStatusSummary(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.storageStatus }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="unstockedQuantity" label="未出库数量" width="120" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalUnstockedQuantity(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.unstockedQuantity }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="unstockedAmount" label="未出库金额" width="120" align="right">
            <template #default="scope">
              <span v-if="!scope.row.isChild" class="parent-row">
                {{ getTotalUnstockedAmount(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.unstockedAmount }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="arrivalDate" label="到货日期" width="120" align="center">
            <template #default="scope">
              <span v-if="!scope.row.isChild">
                {{ getArrivalDateRange(scope.row) }}
              </span>
              <span v-else>
                {{ scope.row.arrivalDate }}
              </span>
            </template>
          </el-table-column>

          <el-table-column prop="remark" label="备注信息" min-width="150">
            <template #default="scope">
              <span v-if="scope.row.isChild">
                {{ scope.row.remark }}
              </span>
              <span v-else>-</span>
            </template>
          </el-table-column>
        </template>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-container pagination-left">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 30, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @update:page-size="handleSizeChange"
          @update:current-page="handleCurrentChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Download, Refresh } from '@element-plus/icons-vue'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import { dateRange } from '../orderTracking'
import TrackingApprovalFilter from '../TrackingApprovalFilter.vue'
import { useOrderTracking } from '../useOrderTracking'

const {
  goodSearchRef, searchConfig, searchFormData, isProductSort, tableAlive, approvalScope, handleApprovalChange,
  currentPageData, currentPage, pageSize, total, loading, exporting,
  handleSearchFormUpdate, handleGoodSearch, handleRefresh, handleExport, handleSizeChange, handleCurrentChange
} = useOrderTracking('sales')

type Group = (typeof currentPageData.value)[number]
const getDateRange = (parent: Group) => dateRange(parent.children.map(child => child.orderDate))
const getArrivalDateRange = (parent: Group) => dateRange(parent.children.map(child => child.arrivalDate))

const getOrderNoSummary = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return '-'
  const orderNos = [...new Set(parent.children.map((child: Group['children'][number]) => child.orderNo))]
  return orderNos.length === 1 ? orderNos[0] : `${orderNos.length}张单据`
}

const getProductSummary = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return '-'
  const products = [...new Set(parent.children.map((child: Group['children'][number]) => child.productName))]
  return products.length === 1 ? products[0] : `${products.length}种商品`
}

const getOrgSummary = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return '-'
  const orgs = [...new Set(parent.children.map((child: Group['children'][number]) => child.orgName))]
  return orgs.length === 1 ? orgs[0] : `${orgs.length}个组织`
}

const getCustomerSummary = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return '-'
  const customers = [...new Set(parent.children.map((child: Group['children'][number]) => child.customerName))]
  return customers.length === 1 ? customers[0] : `${customers.length}个客户`
}

const getWarehouseSummary = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return '-'
  const warehouses = [...new Set(parent.children.map((child: Group['children'][number]) => child.warehouse))]
  return warehouses.length === 1 ? warehouses[0] : `${warehouses.length}个仓库`
}

const getTotalQuantity = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return 0
  return parent.children.reduce((sum: number, child: Group['children'][number]) => sum + child.quantity, 0)
}

const getTotalAmount = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return 0
  return parent.children.reduce((sum: number, child: Group['children'][number]) => sum + child.amount, 0)
}

const getStorageStatusSummary = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return '-'
  const statusCount: Record<string, number> = {}
  parent.children.forEach((child: Group['children'][number]) => {
    statusCount[child.storageStatus] = (statusCount[child.storageStatus] || 0) + 1
  })
  return Object.entries(statusCount)
    .map(([status, count]) => `${status}(${count})`)
    .join(', ')
}

const getTotalUnstockedQuantity = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return 0
  return parent.children.reduce((sum: number, child: Group['children'][number]) => sum + child.unstockedQuantity, 0)
}

const getTotalUnstockedAmount = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return 0
  return parent.children.reduce((sum: number, child: Group['children'][number]) => sum + child.unstockedAmount, 0)
}

// 商品分组的平均单价
const getAverageUnitPrice = (parent: Group) => {
  if (!parent.children || parent.children.length === 0) return 0
  const totalAmount = parent.children.reduce((sum: number, child: Group['children'][number]) => sum + child.amount, 0)
  const totalQuantity = parent.children.reduce((sum: number, child: Group['children'][number]) => sum + child.quantity, 0)
  return totalQuantity > 0 ? (totalAmount / totalQuantity).toFixed(2) : 0
}

const calculateUnitPrice = (child: Group['children'][number]) => {
  return child.quantity > 0 ? (child.amount / child.quantity).toFixed(2) : 0
}
</script>

<style scoped>
.sys.area {
  position: relative;
  padding: 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
}

.operation-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  margin-bottom: 0;
}

.operation-left,
.operation-right {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 16px;
}


.table-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.pagination-container {
  padding: 12px 16px;
  border-top: 1px solid #ebeef5;
  background: #fafafa;
  display: flex;
}

.pagination-left {
  justify-content: flex-start;
}

:deep(.el-table) {
  flex: 1;
}

.parent-row {
  font-weight: 600;
  color: #303133;
}

.child-row {
  color: #606266;
}

.parent-placeholder {
  color: #c0c4cc;
  font-style: italic;
}
</style>
