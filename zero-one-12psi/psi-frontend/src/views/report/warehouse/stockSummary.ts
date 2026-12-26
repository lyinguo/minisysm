interface GoodsData {
  name: string
  number: string
  spce: string
}

interface WarehouseData {
  name: string
}

interface BillData {
  uct: number
  uns: number
  bct: number
}

export interface TableRow {
  goodsData: GoodsData
  warehouseData: WarehouseData
  unit: string
  state: BillData
  buy: BillData
  bre: BillData
  sell: BillData
  sre: BillData
  swapOut: BillData
  swapEnter: BillData
  entry: BillData
  extry: BillData
  balance: BillData
}


export function mapStockSummary(row: Record<string, unknown>): TableRow {
  const amounts = (prefix: string): BillData => ({
    uct: Number(row[prefix + 'Price'] ?? 0),
    uns: Number(row[prefix + 'Nums'] ?? 0),
    bct: Number(row[prefix + 'Total'] ?? 0)
  })
  return {
    goodsData: { name: String(row.name ?? ''), number: String(row.number ?? ''), spce: String(row.spec ?? '') },
    warehouseData: { name: String(row.warehouse ?? '') },
    unit: String(row.unit ?? ''),
    state: amounts('room'),
    buy: amounts('buy'),
    bre: amounts('bre'),
    sell: amounts('sell'),
    sre: amounts('sre'),
    swapOut: amounts('swapOut'),
    swapEnter: amounts('swapIn'),
    entry: amounts('entry'),
    extry: amounts('extry'),
    balance: amounts('sum')
  }
}
