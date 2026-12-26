import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import StockLocations from './StockLocations.vue'

describe('库存查询分仓', () => {
  it('只显示服务说明，不把零库存服务标成预警或待入库', () => {
    const service = mount(StockLocations, { props: { service: true, total: 0, lowStock: true } })
    expect(service.text()).toBe('服务项目（无实物库存）')
    const physical = mount(StockLocations, { props: {
      service: false, lowStock: true, warehouses: [{ warehouseId: 'A', warehouseName: '一号库', stockNum: 0 }]
    } })
    expect(physical.get('.low-stock').text()).toBe('库存预警')
    expect(physical.get('strong').text()).toBe('0')
  })
  it('只给无分仓的零库存显示待入库，不会把有库存的商品显示为零', () => {
    const empty = mount(StockLocations, { props: { total: 0, unit: '件' } })
    expect(empty.get('.virtual').text()).toContain('虚拟待入库仓')
    expect(empty.get('strong').text()).toBe('0 件')
    const unknown = mount(StockLocations, { props: { total: 7, warehouses: [] } })
    expect(unknown.get('.virtual').text()).toContain('虚拟仓 · 待核实')
    expect(unknown.get('strong').text()).toBe('7')
  })

  it('保留真实零库存，按仓库 ID 合计，同名仓库独立显示', () => {
    const view = mount(StockLocations, { props: { warehouses: [
      { warehouseId: 'A', warehouseName: '一号库', stockNum: 0.1 },
      { warehouseId: 'A', warehouseName: '一号库', stockNum: 0.2 },
      { warehouseId: 'B', warehouseName: '一号库', stockNum: 0 }
    ] } })
    expect(view.find('.virtual').exists()).toBe(false)
    expect(view.findAll('strong').map(node => node.text())).toEqual(['0.3', '0'])
  })

  it('保留原仓库编号且不会将缺资料的库存混入真实仓', () => {
    const view = mount(StockLocations, { props: { warehouses: [
      { warehouseId: 'A', warehouseName: '实物仓', stockNum: 3 },
      { warehouseId: 'B', warehouseName: ' ', stockNum: 2 },
      { warehouseId: 'C', warehouseName: '虚拟仓 · C', stockNum: 4 }
    ] } })
    expect(view.findAll('.virtual').map(node => node.text())).toEqual(['虚拟仓 · B2', '虚拟仓 · C4'])
    expect(view.findAll('.location')).toHaveLength(3)
  })
})
