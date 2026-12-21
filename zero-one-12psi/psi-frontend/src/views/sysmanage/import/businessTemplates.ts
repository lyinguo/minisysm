import { utils, writeFileXLSX } from 'xlsx'
import { customerHeaders } from '@/utils/customerWorkbook'
import { productHeaders, supplierHeaders, warehouseHeaders } from '@/utils/masterWorkbook'

export type BusinessType = 'supplier' | 'customer' | 'product' | 'warehouse'

export interface BusinessTemplate {
  type: BusinessType
  name: string
  path: string
  entry: string
  effect: string
  instructions: string
  headers: string[]
  required: string[]
  example: Record<string, string | number>
}

export const templates: BusinessTemplate[] = [
  {
    type: 'supplier', name: '供应商', path: '/supplier-manage', entry: '导入 / 导出',
    effect: '新增供应商档案。商品关联这家供应商后，采购订单才能选它供货。',
    instructions: '编号和名称都要唯一。税率按小数填写，0.13 表示 13%。导入时为整批供应商选择所属组织和负责人。',
    headers: supplierHeaders, required: ['供应商编号', '供应商名称'],
    example: { 供应商编号: 'GYS-DEMO-01', 供应商名称: '示例文具供应商', 供应商类别: '生产厂家', 增值税税率: 0.13, 联系人: '示例联系人' }
  },
  {
    type: 'customer', name: '客户', path: '/customer-manage', entry: '导入 / 导出',
    effect: '新增客户档案，销售开单和收款时可选。不会自动产生销售单或应收款。',
    instructions: '客户编号留空自动生成，已有编号可保留且不能重复。电话和银行账号用文本格式。导入时选择整批客户的所属组织和跟进人。',
    headers: customerHeaders, required: ['客户名称'],
    example: { 客户名称: '示例办公用品店', 客户类别: '常规类别', 客户等级: '常规等级', 联系人: '示例联系人' }
  },
  {
    type: 'product', name: '商品', path: '/product-manage', entry: '批量',
    effect: '新增商品档案，采购、销售和出入库时可选。不会增加实际库存。',
    instructions: '使用新的商品编号和已有商品类别。价格填数字，商品类型填系统使用的整数值。库存阈值是预警数量。',
    headers: productHeaders,
    required: ['商品名称', '商品编号', '商品类别', '购货价格', '销货价格', '零售价格', '库存阈值', '商品类型'],
    example: { 商品名称: '示例笔记本', 商品编号: 'SP-DEMO-01', 商品型号: 'A5', 商品类别: '文具', 商品单位: '本',
      购货价格: 6, 销货价格: 8, 零售价格: 10, 兑换积分: 0, 库存阈值: 20, 商品类型: 1 }
  },
  {
    type: 'warehouse', name: '仓库', path: '/warehouse-manage', entry: '批量',
    effect: '新增仓库档案，采购入库时选收货仓，销售出库时选发货仓。不会自动入库。',
    instructions: '仓库编号不能重复。联系电话用文本格式。每批最多填写 500 行。',
    headers: warehouseHeaders, required: ['仓库编号', '仓库名称'],
    example: { 仓库编号: 'CK-DEMO-01', 仓库名称: '示例文具仓', 联系人: '示例联系人', 仓库地址: '示例园区一号楼' }
  }
]

export function linkedBusiness(code?: string) {
  return templates.find(item => code?.startsWith('psi:import:' + item.type + ':'))
}

export function importLocation(item: BusinessTemplate) {
  return `${item.name}管理 → ${item.entry} → 导入数据`
}

export function templateUsage(row: { templateCode?: string; status?: number }) {
  const target = linkedBusiness(row.templateCode)
  if (!target) {
    return { active: false, label: '仅存档', location: '未关联业务', effect: '业务页不可见。点击“编辑”，选择关联业务并启用。' }
  }
  const active = row.status === 1
  return {
    active, label: active ? '已启用' : '已停用', location: importLocation(target),
    effect: active ? `可在${target.name}管理选择并下载` : `${target.name}管理中已隐藏，启用后可选`
  }
}

export function importWorkbook(template: BusinessTemplate) {
  const { name, headers, required, example, instructions, effect } = template
  const book = utils.book_new()
  // 四个业务入口都只读第一张表，示例单独存放，避免把演示记录导入正式资料。
  const data = utils.aoa_to_sheet([headers])
  const guide = utils.aoa_to_sheet([
    headers, headers.map(key => example[key] ?? ''),
    headers.map(key => required.includes(key) ? '必填' : '选填'), [],
    ['填写方法', '在第一张表从第 2 行开始填写自己的资料，保留第一行表头和列顺序。'],
    ['注意事项', instructions],
    ['导入入口', importLocation(template) + ' → 上传模板'],
    ['业务用途', effect]
  ])
  const widths = headers.map(key => ({ wch: Math.max(18, key.length * 2 + 6, String(example[key] ?? '').length * 2 + 2) }))
  data['!cols'] = widths
  guide['!cols'] = widths
  guide['!merges'] = [4, 5, 6, 7].map(r => ({ s: { r, c: 1 }, e: { r, c: headers.length - 1 } }))
  utils.book_append_sheet(book, data, name === '客户' ? '客户' : '数据')
  utils.book_append_sheet(book, guide, '填写示例')
  return book
}

export function downloadWorkbook(template: BusinessTemplate) {
  writeFileXLSX(importWorkbook(template), template.name + '导入模板（含示例）.xlsx')
}
