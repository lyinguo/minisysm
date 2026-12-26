export const areas = ['采购', '销售', '仓库', '资金', '资料', '报表'] as const
export type Area = typeof areas[number]
export type Action = { area: Area; title: string; hint: string; path: string; words: string }

const actions: Action[] = []
function add(area: Area, title: string, hint: string, path: string, words = '') {
  actions.push({ area, title, hint, path, words })
}

// An existing order must be continued from its register. A direct bill has no order to consume.
add('采购', '向供应商订货', '新建采购订单，先约定买什么、何时到货。', '/purchase-booking', '我要进货 买货 订货 下采购订单')
add('采购', '按订单收货', '找到采购订单，按实际到货数量办理入库。', '/purchase-booking-report', '来货了 货到了 已有采购订单 分批收货')
add('采购', '直接进货', '没有采购订单时开采购单，审核后才增加库存。', '/purchase-order', '直接买货 现货进货 无订单入库')
add('采购', '退给供应商', '从已入库的采购单选择商品和退货数量。', '/purchase-return', '退货给供货商 采购退款')
add('采购', '付这笔货款', '找到已入库的采购单，按本单付款。', '/purchase-order-report', '付货款 付给供应商 查应付')
add('销售', '客户先订货', '新建销售订单，先记录需求，暂不扣库存。', '/sales-booking', '客户下单 客户订货 接单 客户预订')
add('销售', '按订单发货', '查销售订单，按可发数量开销售单。', '/sales-booking-report', '订单出库 已有销售订单 分批发货')
add('销售', '直接卖货', '没有销售订单时开销售单，审核后才扣库存。', '/sales-order', '直接销售 现货销售 卖东西 直接发货')
add('销售', '客户退货', '从已出库的销售单选择退回商品和数量。', '/sales-return', '客户要退货 顾客退款')
add('销售', '收客户货款', '选客户，核对本次收款抵扣哪些欠款。', '/receipt-order', '客户付钱 收钱 回款')
add('仓库', '查还有多少货', '按商品和仓库看现有数量。', '/inventory-query', '查库存 库存还有多少 还有多少货 哪里有货 缺货')
add('仓库', '把货移到另一个仓库', '调拨审核后，调出仓减少、调入仓增加。', '/transfer-order', '移库 调仓 转仓')
add('仓库', '盘点库存', '按实物数量核对账面差异。', '/inventory-check', '盘库 库存不对 清点')
add('仓库', '其他入库', '登记采购和销售退货以外的入库。', '/other-inbound')
add('仓库', '其他出库', '登记销售和采购退货以外的出库。', '/other-outbound')
add('资金', '向客户收款', '确认收进哪个账户、抵扣哪些欠款。', '/receipt-order', '收钱 客户结账')
add('资金', '给供应商付款', '核对付款账户、金额及对应的采购欠款。', '/payment-order', '付钱 付货款')
add('资金', '登记发票', '选择已审核的原单，核对可开金额。', '/purchase-sales-invoice', '开票 收票 开发票')
add('资金', '账户间转账', '把钱从一个资金账户转到另一个。', '/transfer-account')
add('资金', '查已登记发票', '按发票号码或单据编号查记录。', '/purchase-sales-invoice-report', '找发票 查发票')
add('资料', '添加商品', '先登记名称、单位和规格。', '/product-manage', '建商品 新商品')
add('资料', '添加供应商', '记录向谁进货，再维护可供商品。', '/supplier-manage', '添加供货商 谁供货')
add('资料', '添加客户', '记录卖给谁，指定负责跟进的人。', '/customer-manage', '新增客户 顾客')
add('资料', '添加仓库', '设置收货和发货地点。', '/warehouse-manage', '新仓库')
add('资料', '设置收付款账户', '登记账户及开始使用时的余额。', '/fund-account', '添加账户 初期余额')
add('报表', '查进货明细', '按商品、供应商核对采购与退货。', '/report/purchase/detail', '进了什么货')
add('报表', '查销售明细', '按客户和商品核对销售与退货。', '/report/sales/detail', '卖了什么')
add('报表', '查库存变动', '核对哪些单据让库存增加或减少。', '/report/warehouse/receipt-detail', '出入库记录 库存流水')

export function actionsFor(paths: ReadonlySet<string>) {
  return actions.filter(action => paths.has(action.path))
}
export function actionWords(path: string) {
  return actions.filter(action => action.path === path).map(action => action.title + ' ' + action.words).join(' ')
}

// Each item opens a workspace, never a posting action. A linked draft keeps its source context.
const desks = {
  采购: [
    ['/purchase-booking', '先订货'], ['/purchase-booking-report', '按订单收货'],
    ['/purchase-order', '无订单进货'], ['/purchase-order-report', '查入库与付款'],
    ['/purchase-return', '退给供应商'], ['/purchase-return-report', '查退货进度']
  ],
  销售: [
    ['/sales-booking', '客户订货'], ['/sales-booking-report', '按订单发货'],
    ['/sales-order', '无订单卖货'], ['/sales-order-report', '查出库与收款'],
    ['/sales-return', '客户退货'], ['/sales-return-report', '查退货进度']
  ],
  仓库: [
    ['/inventory-query', '查库存'], ['/transfer-order', '跨仓调拨'],
    ['/transfer-order-report', '查调拨进度'], ['/inventory-check', '盘点'],
    ['/other-inbound', '其他入库'], ['/other-outbound', '其他出库']
  ],
  资金: [
    ['/receipt-order', '客户回款'], ['/payment-order', '供应商付款'],
    ['/writeoff-order-report', '查核销记录'], ['/purchase-sales-invoice', '登记发票'],
    ['/purchase-sales-invoice-report', '查发票']
  ]
}

export function deskLinks(current: string, allowed: ReadonlySet<string>) {
  const desk = Object.values(desks).find(items => items.some(([path]) => path === current))
  if (!desk || !allowed.has(current)) return []
  const links = desk.filter(([path]) => allowed.has(path)).map(([path, label]) => ({ path, label }))
  return links.length > 1 ? links : []
}
