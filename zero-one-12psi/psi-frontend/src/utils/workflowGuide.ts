import type { UsageGuide } from './workspaceNavigation'
import { documentTask } from './documentTasks'

const purchase = '采购管理'
const sales = '销售管理'
const stock = '仓库管理'
const finance = '资金管理'

function guide(group: string, summary: string, steps: string[], note?: string): UsageGuide {
  return { group, summary, steps, note }
}

const receipt = guide(finance, '收到客户货款后，先保存收款草稿，再核对这笔钱要结清哪些销售单。', [
  '点“新建收款草稿”，选择客户、到账账户和实收金额，保存草稿。',
  '点“核对结算方案”。客户指定了单号时，核对每张销售单的分配金额，确认是否要抵扣退货。',
  '分配金额与实收一致后，点“确认收款并核销”。入账后账户余额增加，客户应收减少。'
], '默认按旧账优先建议分配。销售单已登记的实收金额不要再收一次。')

const payment = guide(finance, '支付供应商货款时，核对采购单号、退货抵扣和实际付款账户。', [
  '只付某一张采购单时，在已入库的采购单详情点“按本单付款”。多单结算可在这里新建付款草稿。',
  '保存后核对结算方案。各采购单本次付款减去退货抵扣，应等于实际支付金额。',
  '确认付款并核销后，账户余额和供应商应付同时减少。'
], '要撤销已付款的入库，先检查本次付款记录和后续关联，再按相反顺序撤销。')

const business: Record<string, UsageGuide> = {
  '/work-tasks': guide('工作台', '查看分给自己的档案和单据，管理员能查看全部任务。', [
    '选择业务类型，切到“待跟进”查看未处理的事项。',
    '点“跟进”记录联系结果和下一步安排。管理员可按负责人筛选和转交任务。',
    '单据状态随业务操作更新，保存跟进记录不会审核单据。'
  ]),
  '/purchase-order': guide(purchase, '登记实际到货。已有采购订单时，先从采购订单查单，按实收数量生成采购单。', [
    '有订单时，在采购订单中点“收货及入库进度”。直接进货时，在本页选择供应商、商品和入库仓库。',
    '按实收数量填写单价和数量，核对这次付款的金额与账户，再保存草稿。',
    '打开采购单详情，先核对，再审核入库。未付货款记入供应商应付。'
  ], '同一次到货只录一次。已从订单生成草稿时，直接查单继续处理。'),
  '/purchase-order-report': guide(purchase, '按采购单号找到这次到货，打开详情核对、审核入库或查看待付款。', [
    '找到草稿，核实仓库、实收数量、单价及本次已付金额。',
    '核对后再审核。审核入库增加库存，已付部分记录付款，未付部分记应付。',
    '需要补付时，从已入库的采购单点“按本单付款”。'
  ], '有付款、退货或其他关联记录时，先处理关联单据，再反审核入库。'),
  '/purchase-return': guide(purchase, '从已审核的采购单选择本次退给供应商的商品。', [
    '按原采购单号或供应商查询，点“选择此来源”。',
    '只填写这次实际退回的数量，核对批次、序列号和退款账户，保存草稿。',
    '到已保存退货单核对并审核，商品才从原仓库扣减。'
  ]),
  '/purchase-return-report': guide(purchase, '查看退货草稿，核实退货出库数量和供应商实际退款。', [
    '按退货单号或供应商查询，打开单据核对来源和退货数量。',
    '核对后审核。审核时减少原仓库存，按退款和抵扣处理资金与应付。',
    '需要更正时先处理关联结算，再反审核、反核对。'
  ]),
  '/sales-booking-report': guide(sales, '查看客户订货和发货进度。订单审核后，按可发数量开销售单。', [
    '找到客户订单，确认商品和数量，再审核订单。审核订单不会实际出库。',
    '点“开销售单”，有货的仓库可以分仓发货。指定仓缺货时先调拨，总量不足再采购差额。',
    '已有销售单草稿时，先检查已占用的数量，继续处理那张草稿。'
  ]),
  '/sales-order-report': guide(sales, '查找本次发货的销售单。核对数量和发货仓库后，审核才会扣库存。', [
    '打开详情，核实客户、发货仓库、数量及实收金额。有修改先保存。',
    '先核对，再审核。审核后扣减库存，已收部分计入账户，未收部分形成客户应收。',
    '客户后续补款时，在收款单核对原销售单号和分配金额。退货时从已出库的销售单选商品。'
  ], '需要更正时，先检查收款、退货等关联记录，解除占用后才能反审核。'),
  '/sales-return-report': guide(sales, '查看退货单的处理进度，确认退回数量、实际退款和应收抵扣。', [
    '查询退货单，打开详情，核实原销售单和本次实际收回的商品。',
    '核对后审核入账，库存才会增加。实际退款由账户支付，剩余部分冲减应收。',
    '如需修改，先处理关联结算，再反审核、反核对。'
  ]),
  '/receipt-order': receipt,
  '/receipt-order-report': receipt,
  '/payment-order': payment,
  '/payment-order-report': payment,
  '/inventory-query': guide(stock, '查某件商品放在哪些仓库，各有多少库存。', [
    '按商品查询，再选仓库缩小范围。需要跨仓找货时先清除仓库条件。',
    '对数量有疑问时，到商品收发明细表查对应的入库、出库和调拨记录。'
  ], '账面库存和订单实际可发量可能不同。发货前回到销售订单核对占用和配货结果。'),
  '/batch-query': guide(stock, '按商品、仓库或批次核对同一批货的结存情况。', ['先确定商品，再缩小到仓库与批次。','开单时核对实物批次和生产日期，避免把不同批次记在一起。']),
  '/serial-query': guide(stock, '用单件商品的序列号查找记录，核对实物与系统是否一致。', ['输入序列号查询。没有结果时检查字符和筛选条件。','办理出入库或退货时，核对所选商品对应的序列号。']),
  '/inventory-check': guide(stock, '盘点填实物数量。保存时记录账面数，审核时才按差额调整库存。', [
    '选择商品、仓库及需要盘点的批次，只录入本次盘点的范围。',
    '录入实际清点的数量并保存。对比账面和实盘差异，再审核调整。',
    '保存后库存发生变化时，重新清点并核实差额。'
  ], '同一差异不要再用其他入库或其他出库重复调整。'),
  '/transfer-order': guide(stock, '同一批货在仓库之间移动。审核后调出仓减少，调入仓增加。', [
    '选调出仓、调入仓及商品，填本次调拨数量，保存草稿。',
    '确认两个仓库和实物数量，审核调拨。为销售备货时，回到来源订单重新核对可发量。'
  ], '调入的货已经出库时，先处理后续出库，再撤销调拨。'),
  '/other-inbound': guide(stock, '登记赠品等非采购入库。向供应商买货请用采购单，才能记录应付。', ['添加商品，选择入库仓库，填数量和单位成本。','保存草稿，核对后审核入库，再查库存变化。']),
  '/other-outbound': guide(stock, '登记损耗、赠出等非销售出库。发货给客户收钱时请用销售单。', ['选择出库商品、仓库和实际数量。','保存草稿，核对后审核出库，再查库存变化。']),
  '/transfer-account': guide(finance, '登记公司两个账户之间的调账，审核后才更新系统余额。', ['选择转出和转入账户，填写金额，核对预计余额。','保存草稿，确认账户方向和金额后审核入账。系统不会向银行发起转账。']),
  '/writeoff-order': guide(finance, '选择收款、付款或查询已有的核销记录。', [
    '收到客户货款选收款单，支付供应商选付款单。先查原单是否已登记这笔钱。',
    '保存后核对结算方案，再确认分配金额和退货抵扣。'
  ], '没有实际收付款时，请交财务核对，勿重复登记资金。'),
  '/writeoff-order-report': guide(finance, '按单号查询独立核销记录。', [
    '默认显示所有日期，可按单据编号查询，或展开更多筛选。点单号查看本行记录。',
    '要查看随收付款完成的核销，请从原收款单或付款单核对分配明细。'
  ]),
  '/other-income': guide(finance, '登记已经收到的其他收入。客户支付货款请用收款单。', ['选结算账户、收入类别和实际金额。多项收入可添加一行。','保存草稿后审核入账。下载试算表不会记账。']),
  '/other-expense': guide(finance, '登记已经付出的其他支出。供应商货款请用付款单。', ['选结算账户、支出类别和实际金额。多项支出可添加一行。','保存草稿后审核入账。下载试算表不会记账。']),
  '/other-income-report': guide(finance, '按单号、日期或客户定位其他收入。', ['在详情中核对结算账户和收款金额。', '审核后增加系统余额。撤销前先核对流水。']),
  '/other-expense-report': guide(finance, '按单号、日期或供应商定位其他支出。', ['在详情中核对结算账户和付款金额。','审核后减少系统余额。撤销前先核对流水。']),
  '/purchase-sales-cost': guide(finance, '查找购销单据上登记的费用，核对后办理费用结算。', ['查询费用来源，核对单号、费用和结算对象。','确认本次结算范围，办理后到费用报表核对。']),
  '/purchase-sales-invoice': guide(finance, '按原购销单据核对需开票的金额，登记开票记录。', ['勾选已审核的原单，核对本次开票金额。相同类型、组织和往来单位的单据可合并登记。','确认登记后系统自动生成不可修改的发票号码。点“查看这张发票”核对记录。']),
  '/purchase-sales-cost-report': guide('报表查询', '查每笔购销费用的来源、金额和结算状态。', ['按单据类型或往来单位查询。','要办理结算，请到购销费用页面核对原单。']),
  '/purchase-sales-invoice-report': guide('报表查询', '按原单编号查开票记录，核实金额和发票号码。', ['先筛选原购销单据。','打开详情核对开票日期、抬头和附件。']),
  '/warehouse-manage': guide('基础资料', '维护实际存放商品的地点。采购时选入库仓，销售时从有货的仓库发货。', ['先搜索仓库，避免同一地点建两次。','新增时核对名称和所属组织。保存后可在库存查询中按仓库找货。'], '新建仓库不会自动增加库存。'),
  '/org-structure': guide('高级设置', '维护公司的部门层级，供用户、仓库和业务资料选择所属组织。', ['确认上级部门，再新增下级组织。','调整后检查相关人员、账号和业务资料归属。']),
  '/staff-manage': guide('高级设置', '维护办理业务的人员资料。需要登录系统时，另到用户管理分配账号和角色。', ['按人员名称查询是否已建档。','核对组织和联系方式后保存，在单据中选择关联人员。']),
  '/operation-log': guide('高级设置', '追查谁在什么时间做了哪项操作。', ['先缩小时间范围，定位操作记录。','再回到对应单据查当前状态，核对库存或资金结果。']),
  '/account-manage': guide('高级设置', '按日期查看结账记录。库存和往来款项核对完成后再结账。', ['核对结账日期及未处理单据，确认业务期间。','执行后查看操作时间和操作人。需要更正时先确认反结账影响。']),
  '/system/summary': guide('高级设置', '从库存余额追查收发差异。本页仅提供核对入口，不重算成本。', ['先查看库存余额，再按商品和仓库查收发明细。','找到差异单据后，核对收发汇总和操作日志。']),
  '/product-category': guide('辅助资料', '给商品分类，便于建档和按类别筛选。', ['先查是否已有同类。','维护分类后，到商品管理为商品选类别。']),
  '/income-expense-category': guide('辅助资料', '给其他收入和支出分用途，方便记账和查询。', ['先分清收入和支出，再维护类别。','录入其他收支时选对应类别。']),
  '/memo-manage': guide('辅助资料', '制作条形码或二维码。想扫码找商品，请核对商品档案中登记的条码。', ['选条码类型，填写名称和内容。','生成后试扫，核对扫码结果与实际用途。']),
  '/auxiliary-property': guide('辅助资料', '维护颜色、尺寸等商品属性，帮助区分同一种商品的不同规格。', ['先确定需要区分的属性。','维护属性选项，回到商品档案核对关联。']),
  '/attachment-manage': guide('辅助资料', '选择工作台常用功能，减少每次找菜单的步骤。', ['按业务分组选入口，点击“保存配置”。','回工作台查看常用功能。快捷入口不会增加账号权限。']),
  '/file-manage': guide('辅助资料', '上传和查找附件，按文件类型或使用状态确认资料去向。', ['按文件名筛选，检查是否正在使用。','需要上传时选文件并确认，删除前先核实是否关联业务单据。'])
}

const reports: Record<string, string> = {
  'purchase/order-followup': '查哪些采购订单还没收齐。办理收货请进入采购订单查单。',
  'purchase/detail': '逐笔核对采购的商品、数量和金额，定位具体采购单。',
  'purchase/summary': '按所选维度汇总采购量和金额。需要追到原单时查采购明细。',
  'purchase/payment': '对照采购金额和付款情况，找出还需核对的供应商货款。',
  'purchase/ranking': '比较同一期间内的采购排名，先确认排名依据。',
  'sales/order-followup': '查销售订单的发货进度。要继续发货，请进入销售订单查单。',
  'sales/detail': '逐笔追查售出的商品、数量和金额，定位具体销售单。',
  'sales/summary': '按所选维度汇总销量和销售额。需要核对每笔交易时查销售明细。',
  'sales/receipt': '对照销售和收款情况，查客户货款。登记到账请用收款单。',
  'sales/ranking': '比较同一期间的销售排名，先确认排序依据。',
  'sales/profit': '对照销售收入和成本查看销售利润，实际到账金额请查销售收款表。',
  'warehouse/inventory-summary': '按仓库和商品查库存数量与金额，追查变动时看商品收发明细。',
  'warehouse/receipt-detail': '逐笔追查入库、出库或调拨造成的库存变化。',
  'warehouse/receipt-summary': '查看一段时间内商品的收发合计和结存，核实仓库进出情况。',
  'fund/current-account': '查各资金账户的收支和余额，核对银行或现金流水。',
  'fund/receivable-detail': '逐笔查客户应收款变动，定位尚需核对的销售与收款记录。',
  'fund/payable-detail': '逐笔查供应商应付款变动，定位采购与付款记录。',
  'fund/other-receipt-detail': '查其他收入和支出的明细，核对记账类别与金额。',
  'fund/customer-statement': '选择一家客户，按销售单和退货单核对已核销金额与未收余额。同名客户请从列表选择。',
  'fund/supplier-statement': '选择一家供应商，按入库单和退货单核对已核销金额与未付余额。同名供应商请从列表选择。',
  'fund/profit-statement': '核对一个期间的收入、成本、费用和经营利润。',
  'fund/debt-age-analysis': '找出有未结往来款的单位，再查应收或应付明细核对原单。'
}

type Link = { path: string; label: string }
const related: Record<string, Link> = {
  '/writeoff-order-report': { path: '/writeoff-order', label: '选择结算业务' },
  '/writeoff-order': { path: '/writeoff-order-report', label: '查核销记录' },
  '/report/purchase/order-followup': { path: '/purchase-booking-report', label: '查订单与收货' },
  '/report/sales/order-followup': { path: '/sales-booking-report', label: '查订单与发货' },
  '/inventory-query': { path: '/report/warehouse/receipt-detail', label: '查收发明细' },
  '/batch-query': { path: '/inventory-query', label: '查库存' },
  '/serial-query': { path: '/inventory-query', label: '查库存' },
  '/inventory-check': { path: '/inventory-query', label: '查库存' },
  '/fund-account': { path: '/report/fund/current-account', label: '查资金流水' },
  '/warehouse-manage': { path: '/inventory-query', label: '查库存' },
  '/memo-manage': { path: '/product-manage', label: '核对商品条码' },
  '/product-category': { path: '/product-manage', label: '查看商品' },
  '/product-manage': { path: '/inventory-query', label: '查库存' },
  '/supplier-manage': { path: '/purchase-booking', label: '开采购订单' },
  '/customer-manage': { path: '/sales-booking', label: '开销售订单' },
  '/report/fund/receivable-detail': { path: '/receipt-order', label: '办理收款' },
  '/report/fund/payable-detail': { path: '/payment-order', label: '办理付款' },
  '/report/fund/customer-statement': { path: '/sales-order-report', label: '查销售单' },
  '/report/fund/supplier-statement': { path: '/purchase-order-report', label: '查采购单' },
  '/report/warehouse/inventory-summary': { path: '/report/warehouse/receipt-detail', label: '查收发明细' },
  '/report/warehouse/receipt-summary': { path: '/report/warehouse/receipt-detail', label: '查收发明细' },
  '/report/warehouse/receipt-detail': { path: '/inventory-query', label: '查库存' },
  '/report/sales/receipt': { path: '/receipt-order', label: '办理收款' },
  '/report/purchase/payment': { path: '/payment-order', label: '办理付款' }
}

// A related link opens a permitted screen. Only the document's own actions can carry a source ID.
export function relatedAction(path: string, allowed: ReadonlySet<string>): Link | undefined {
  const base = path.replace(/-report$/, '')
  const register = base + '-report'
  let next = related[path]
  if (!next && path.startsWith('/report/purchase/')) next = { path: '/purchase-order-report', label: '查采购单' }
  if (!next && path.startsWith('/report/sales/')) next = { path: '/sales-order-report', label: '查销售单' }
  // Receipts and payments already include their own register and new-document action.
  const task = documentTask(register)
  if (!next && task && base !== '/receipt-order' && base !== '/payment-order') {
    next = path === base
      ? { path: register, label: '查单与处理' }
      : { path: base, label: base.endsWith('-return') ? '按原单退货' : '新建' + task.name }
  }
  return next && allowed.has(next.path) ? next : undefined
}

export function workflowGuide(path: string): UsageGuide | undefined {
  if (!path.startsWith('/')) return undefined
  if (business[path]) return business[path]
  const task = documentTask(path)
  if (task) {
    const base = business[path.replace(/-report$/, '')]
    return guide(base?.group || task.group + '管理', '查找已保存的' + task.name + '，打开详情核对' + task.purpose + '。', [
      '查询对应单号，检查日期和处理状态。',
      '打开需要处理的记录，按当前状态核对明细。已存在的草稿无需再开一张。'
    ], base?.note)
  }
  if (!path.startsWith('/report/')) return undefined
  const summary = reports[path.slice('/report/'.length)]
  if (summary) return guide('报表查询', summary, [
    '先核对查询范围，按页面提供的条件筛选。',
    '对数量或金额有疑问时，记下单号或往来单位，回到相关明细或原单核对。'
  ], '报表用于查数。切换到业务页后，按单号重新定位原单，不会自动开单或记账。')
  return undefined
}
