import { workflowGuide } from './workflowGuide'
import { pageLabel, reportPath } from './documentTasks'
import type { Menu } from '@/apis/login/type'

/** 同一父级可能分批返回同名的纯分组。仅合并导航展示，不改变原菜单和授权。 */
export function sidebarGroups(menus: Menu[]): Menu[] {
  const groups = new Map<string, Menu>()
  const items: Menu[] = []
  for (const menu of menus) {
    if (!menu.children?.length || menu.href || menu.hasReport || !menu.text) {
      items.push(menu)
      continue
    }
    const group = groups.get(menu.text)
    if (group) {
      group.children?.push(...menu.children)
    } else {
      const entry = { ...menu, children: [...menu.children] }
      groups.set(menu.text, entry)
      items.push(entry)
    }
  }
  return items
}

// Display-only grouping. Keep the server menu intact for permission checks.
export function dailyMenus(menus: Menu[]) {
  function visible(items: Menu[]): Menu[] {
    return sidebarGroups(items).flatMap(item => {
      if (item.href === '/purchase-sales-cost') return []
      if (!item.children?.length) return [item]
      const children = visible(item.children)
      return children.length || item.href ? [{ ...item, children }] : []
    })
  }
  const business: Menu[] = []
  const masters: Menu[] = []
  const settings: Menu[] = []
  for (const item of visible(menus)) {
    if (!item.href && !item.hasReport && item.children?.length && ['系统参数', '系统配置'].includes(item.text)) {
      for (const child of item.children) {
        if (child.text === '基础资料' && !child.href && !child.hasReport && child.children?.length)
          masters.push(child)
        else settings.push(child)
      }
    } else business.push(item)
  }
  if (settings.length) business.push({ id: 'workspace-settings', icon: '', text: '系统管理', children: sidebarGroups(settings) })
  return [...sidebarGroups(masters), ...business]
}

const protectedSettings = new Set([
  '/system/backup', '/system/summary', '/system-settings', '/org-structure',
  '/user-role', '/user-manage', '/staff-manage', '/operation-log', '/account-manage',
  '/doc-numbering', '/purchase-sales-cost'
])
export function canOpenSettings(path: string, menus: Menu[], admin: boolean) {
  const canonical = path.replace(/\/+$/, '').toLowerCase()
  if (admin || (!canonical.startsWith('/sysmanage/') && !protectedSettings.has(canonical))) return true
  if (canonical === '/purchase-sales-cost') return false
  function granted(items: Menu[]): boolean {
    return items.some(item => item.href?.split(/[?#]/)[0].replace(/\/+$/, '').toLowerCase() === canonical
      || (!!item.children && granted(item.children)))
  }
  return granted(menus)
}

export interface NavigationEntry { path: string; label: string; group: string }
export function navigationEntries(menus: Menu[], exists: (path: string) => boolean): NavigationEntry[] {
  const entries = new Map<string, NavigationEntry>()
  function add(path: string | undefined, label: string, group: string) {
    if (!path?.startsWith('/') || path.startsWith('//') || !exists(path)) return
    if (!entries.has(path)) entries.set(path, { path, label: pageLabel(path, label), group })
  }
  function visit(items: Menu[], parents: string[] = []) {
    for (const item of items) {
      const group = parents.join(' / ')
      add(item.href, item.text, group)
      if (item.hasReport) add(reportPath(item), item.text + '报表', group)
      if (item.children?.length) visit(item.children, [...parents, item.text])
    }
  }
  visit(dailyMenus(menus))
  return [...entries.values()]
}

export interface UsageGuide { group: string; summary: string; steps: string[]; note?: string }
const guides: Record<string, UsageGuide> = {
  '/system-settings': {
    group: '系统设置', summary: '维护客户、供应商和商品的下拉选项，设置单据物流公司和工作台公告。',
    steps: ['例如要给客户分类，选择「客户类别」，输入“经销商”并添加。', '在下方试选，确认后点击「保存客户类别」。', '点击「去客户管理」，新增客户时就能选择“经销商”。'],
    note: '保存会影响团队今后的选择，不会更改已有资料。功能参数仅供查看。'
  },
  '/doc-numbering': {
    group: '高级设置',
    summary: '系统在新建单据时自动生成编号，保存后不可修改。这里只提供查询和复制。',
    steps: [
      '在「已保存单据」里选择单据类型，按完整编号或部分字符查询。',
      '点击「复制」后，可到对应的业务列表查询单据详情。',
      '查看以前单独生成的编号，请切换到「历史领号」。'
    ],
    note: '历史领号记录与业务单据分开，领号并不表示已开单。'
  },
  '/system/backup': { group: '系统设置', summary: '生成并下载当前业务数据库的SQL备份，留存维护前的数据。', steps: ['使用系统管理员账号，检查Docker与MySQL备份环境。', '生成并下载备份，确认浏览器保存SQL文件。', '将备份妥善保管，恢复前先在独立空数据库中验证。'], note: '只备份数据库，不包含上传附件、Redis及服务配置；下载文件包含账号与业务数据，不应上传到公开仓库。' },
  '/dashboard': { group: '工作台', summary: '从业务入口开始，按资料准备、业务录入、结果查询的顺序使用系统。', steps: ['点“我要进货”或“我要卖货”，根据实际情况选下一步。第一次开单可先展开资料清单。', '已有订单就按订单收货或发货。没有订单才选择直接进货或直接卖货。', '上次没做完？在“待跟进”找到原单，点右侧按钮接着办。点“查看全部”可按编号搜索。'] },
  '/user-manage': { group: '账号与权限', summary: '维护系统登录账号，为用户选择所属组织和角色。', steps: ['先准备组织和角色，再点击“新增用户”。', '填写名称、登录账号、手机号和初始密码；组织和角色均需选择。', '点击“编辑”维护资料，修改已有用户时密码留空表示保持原密码。'], note: '登录账号创建后不能修改；被历史业务引用的用户不能直接删除。' },
  '/user-role': { group: '账号与权限', summary: '维护角色及其功能权限和数据范围，再将角色分配给用户。', steps: ['新增角色并填写容易识别的名称。', '按职责选择功能权限和数据范围，核对后保存。', '回到用户管理分配角色，再使用对应用户验证实际访问范围。'], note: '菜单是否显示、接口是否允许、数据范围是否受限，需要分别检查。' },
  '/product-manage': {
    group: '基础资料', summary: '维护开单时可选的商品。采购时找不到供货商，可在商品行点“供货商”核对供货关系。',
    steps: ['新增时填写商品名称，选择类别和单位。包装条码可以留空。', '保存后生成 SP、年月日时分秒和六位当日流水号，可直接复制。', '点击「按编号查看」定位商品，再点「供货商」维护采购关系。'],
    note: '旧商品编号保留。批量导入时编号留空自动生成，填写旧编号时不能重复。'
  },
  '/customer-manage': { group: '基础资料', summary: '维护销售对象和负责人。开单时找不到客户，先核对所属组织。', steps: ['新增客户，填写名称、归属和联系方式，保存时自动生成编号。', '通过名称或编号查询客户，打开详情后维护资料。', '批量录入时先下载模板，按列填写后上传；导出前先选择记录。'], note: '已经关联单据或存在未结清余额的客户需要保留，不能直接删除。' },
  '/supplier-manage': { group: '基础资料', summary: '维护向谁采购以及对方能供哪些商品。建档后还要核实商品供货关系。', steps: ['新增供应商，填写名称并选择组织和跟进人，保存时自动生成编号。', '在采购业务中选择已维护的供应商。', '批量录入前先下载本页面模板，填写后再导入。'], note: '已被业务引用或有未结清余额的供应商不能直接删除。' },
  '/sysmanage/import': { group: '系统配置', summary: '这里决定业务人员能下载哪些 Excel 模板。填好后到对应的业务页面导入，才会新增资料。', steps: ['点击“新增模板”，选择客户、供应商、商品或仓库。也可以从已有文件的编辑窗口设置关联。', '使用标准格式生成模板，或上传首表只有表头的 Excel。填写示例请放在第二张表。', '启用后前往对应的管理页面，在“导入数据”中下载模板，填好再上传。'], note: '旧文件失效只影响该文件的下载，可更换文件或使用标准模板。停用只会移除业务页的下载选项。' },
  '/sysmanage/dictionary': { group: '系统配置', summary: '先建字典类型，再添加字典项。例如，“文件类型”下有“采购订单”和“销售订单”。', steps: ['在“字典类型”中查询分类。找不到时，点“新增字典类型”。', '点某个类型右侧的“查看字典项”，就能看到这一组的选项。', '点“新增字典项”，填写用户看到的名称和系统保存的字典值。同一类型下，名称和值都不能重复。'], note: '只有接入该字典的页面会使用这些选项。修改字典值可能影响历史数据。类型下还有字典项时无法删除该类型。' },
  '/sysmanage/menu': { group: '系统配置', summary: '维护导航名称、层级和页面入口，再结合角色配置菜单访问。', steps: ['选择上级菜单，确认新增位置。', '填写名称和有效页面路径，检查是否需要关联报表。', '保存后核对导航及角色权限配置。'], note: '菜单入口不等于业务功能或接口授权；有子菜单或关联权限时不能直接删除。' },
  '/fund-account': { group: '基础资料', summary: '维护收付款使用的资金账户，区分期初余额和业务产生的当前余额。', steps: ['新增账户并核对名称、编号、组织和期初余额。', '收款、付款和转账时选择对应资金账户。', '通过账户流水核对业务发生后的余额。'], note: '已有业务流水后不要用修改期初余额来调整当前余额。' }
}
export function usageGuide(path: string): UsageGuide {
  if (path === '/report/purchase/detail' || path === '/report/sales/detail') {
    const purchase = path === '/report/purchase/detail'
    const subject = purchase ? '采购入库' : '销售出库'
    const partner = purchase ? '供应商' : '客户'
    return {
      group: '报表查询',
      summary: `只统计已审核的${subject}和退货。点“详情”查看单价、折扣和税额。`,
      steps: [
        `按商品、单号、${partner}或仓库搜索。不填条件可查看全部记录。`,
        '展开“更多筛选”可选日期和单据类型。只看退货时选退货单，再点搜索。',
        '底部分开显示本页的含税金额。导出会包含符合条件的所有页。'
      ],
      note: '草稿和已反审核的单据不计入明细。历史资料缺失时请按单号查原单。'
    }
  }
  const workflow = workflowGuide(path)
  if (workflow) return workflow
  if (path === '/sales-order') return {
    group: '销售管理', summary: '选择客户，添加本次要发货的商品，核对发货仓库和数量后保存草稿。',
    steps: ['点击“添加商品”，按名称、编号或条码搜索。点击商品行选中，填好数量后点“加入销售单”。', '为商品选择发货仓库，可以统一选择，也可以分行设置。核实售价和数量，需要更多商品可点“继续添加商品”。', '填写收款信息后保存草稿，点“去核对销售单”。核对并审核后才会扣库存。'],
    note: '从销售订单开单时，商品和仓库已带入。只需核对本次发货数量，余量可下次再发。'
  }
  if (path === '/sales-return') return {
    group: '销售管理', summary: '从已出库的销售单选商品，填写本次退货数量和退款金额。核对后审核入账。',
    steps: ['按客户或销售单号查询，点“开退货单”。已有退货记录时，可直接查看原草稿。', '只勾选实际退回的商品。需要退款时填写金额并选择付款账户，余款冲减客户应收。', '保存草稿后核对商品和金额，再点“审核并入账”。', '需要更正时，已审核的退货单先反审核，再反核对后修改。'],
    note: '草稿占用可退数量，保存和核对都不退库存、不记退款。缺少出库凭据的历史销售单须先核实。'
  }
  if (path === '/sales-booking') return {
    group: '销售管理', summary: '保存订单后可继续修改。审核订单后开销售单，核对并审核销售单才会出库。',
    steps: ['选择客户和商品后，系统按库存自动配货。仅需从固定地点发货时才指定仓库。','核对数量和金额后保存。修改后先保存修改，再点“审核订单”。','审核订单后点击“开销售单”，按可发量分仓发货。指定仓缺货可先调拨，各仓都不够时仅将差额转采购。','回到销售订单可查看关联销售单，待核对的草稿会占用可开数量。'],
    note: '已审核订单如需修改，先反审核。若已开销售单，请先处理下游单据。'
  }
  if (path === '/purchase-booking-report') return {
    group: '采购管理', summary: '查询订单、提交审批或办理收货。到货后按实收数量生成采购单，审核采购单后才会入库。',
    steps: ['点击订单右侧“提交审批”。需要修改时，先在该行撤回提交。', '审核人可筛选“待审核”，勾选多张订单点“批量审核”，也可逐单查看明细。审核订单不会入库或付款。', '点击“收货及入库进度”，核对已入库、待入库占用和可生成数量，填写本次数量及新采购单日期，编号自动生成。数量0表示本次不收该行。', '生成后自动打开对应采购单。先核对实收商品，再审核入库并登记应付或付款。'],
    note: '未入库草稿仍占用订单数量；预览会列出已生成采购单，可点击继续处理。删除未核对、无关联的草稿后才能释放占用，不要重复开单。'
  }
  if (path === '/purchase-booking') return {
    group: '采购管理', summary: '采购订单只记录订货计划，不增加库存。可选多种商品统一送审，到货后按订单收货。',
    steps: ['先填预计到货日期，实际收货日期等货到后再登记。选“统一入库仓库”，点“添加商品”可勾选多种商品。', '选择“统一供货商”。个别商品可单独改仓，之后追加商品仍沿用统一仓库。要取消分仓，点“全部改用此仓”。', '如需建立或恢复供货关系，请先核实供货商能供应这些商品。无维护权限时可请资料管理员关联。', '核对入库仓库、数量、单价和金额后点击“保存并提交审批”。暂不送审可点“保存草稿”。'],
    note: '一家供货商用原编号，多家共用主编号并加尾号。审核人可在保存结果中整批审核。到货后点击“收货及入库进度”，按实收数量生成采购单。'
  }
  if (guides[path]) return guides[path]
  if (path.startsWith('/report/') || path.endsWith('-report') || path === '/purchase-sales-cost') return {
    group: '报表查询', summary: '按日期和业务对象筛选记录，查看明细、汇总及相关单据。',
    steps: ['先确认查询日期和业务类型，再补充单位、仓库或商品等条件。', '执行查询，检查记录数量和汇总口径。', '需要逐笔核对时打开单据详情；导出、打印前确认当前筛选条件。'], note: '明细表用于逐笔追溯，汇总表用于分组统计；没有记录时先检查日期和筛选条件。'
  }
  if (/purchase|sales|receipt-order|payment-order|other-income|other-expense|transfer-account|writeoff/.test(path)) return {
    group: '业务单据', summary: '录入业务对象和单据明细，核对后保存，并按业务需要执行审核。',
    steps: ['先准备客户或供应商、商品、仓库和资金账户等关联资料。', '选择业务对象，填写日期、数量、单价及必要明细后保存。', '核对单据状态，再进行审核、收付款或后续处理；到对应报表检查结果。'], note: '保存和审核含义不同。已审核记录需按页面规则处理，操作前请确认库存和资金影响。'
  }
  if (/inventory|inbound|outbound|warehouse|transfer-order|batch|serial/.test(path)) return {
    group: '库存管理', summary: '按仓库和商品查看库存，或维护入库、出库、调拨及盘点业务。',
    steps: ['确认商品、仓库、批次或序列号等查询范围。', '查询页面按条件查看；单据页面先录入并核对明细。', '审核操作前确认数量及状态，操作后查询库存和相关记录。'], note: '调拨需要区分调出仓库和调入仓库；查询库存与修改库存是不同操作。'
  }
  if (/system|sysparams|parameter|number|period/.test(path)) return {
    group: '系统设置', summary: '查看和维护系统规则，调整前先确认适用业务及页面说明。',
    steps: ['阅读当前设置项说明，确认是否允许修改。', '核对变更对编号、期间和业务处理的影响后保存。', '在对应业务页面验证实际效果。'], note: '只读或标注待完善的规则不代表已经在全部业务中生效。'
  }
  return { group: '资料维护', summary: '查询已有资料，或新增、编辑业务需要的基础信息。', steps: ['先搜索已有记录，避免重复创建。', '新增时填写必填项，保存后重新查询并检查详情。', '批量操作先选择记录，导入时使用当前页面提供的模板。'] }
}
