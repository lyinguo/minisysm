import { expect, it } from 'vitest'
import { mapStockSummary } from './stockSummary'

it('preserves report labels, transfers and fractional balances', () => {
  const row = mapStockSummary({
    name: '滤芯', number: 'A6', warehouse: '二号库', spec: '标准', unit: '件',
    roomNums: 1.5, swapInNums: 2, swapOutNums: 1, buyNums: 10, breNums: 2, sellNums: 3, sreNums: 1,
    sumNums: '8.5', sumTotal: '85.5'
  })
  expect(row.goodsData.name).toBe('滤芯')
  expect(row.warehouseData.name).toBe('二号库')
  expect(row.swapEnter.uns).toBe(2)
  expect(row.state.uns + row.swapEnter.uns - row.swapOut.uns + row.buy.uns - row.bre.uns
    - row.sell.uns + row.sre.uns).toBe(row.balance.uns)
  expect(row.balance.bct).toBe(85.5)
})
