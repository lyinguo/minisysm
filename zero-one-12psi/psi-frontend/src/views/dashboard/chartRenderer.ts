import type { EChartsOption } from 'echarts'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { ChartModel } from './dashboardPanel'

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer
])

const COLOR_NEG = '#d58c47'
const COLOR_POS = '#139888'


export const create = echarts.init

export function optionFor(model: ChartModel): EChartsOption {
  if (model.kind === 'trend') {
    const option: EChartsOption = {
      tooltip: { trigger: 'axis', confine: true },
      grid: { top: 26, left: 8, right: 22, bottom: 10, containLabel: true },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: model.rows.map((d) => d.date),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: '#e0eaed' } },
        axisLabel: {
          margin: 15,
          color: '#708792',
          hideOverlap: true,
          formatter: (value) => value.replace(/^\d{4}-/, '')
        }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: '#708792' },
        splitLine: { lineStyle: { type: 'dashed', color: '#e3ebed' } }
      },
      series: [
        {
          name: model.title,
          type: 'line',
          smooth: 0.2,
          symbol: 'circle',
          symbolSize: 7,
          showSymbol: model.rows.length <= 8,
          color: COLOR_POS,
          lineStyle: { width: 3 },
          data: model.rows.map((d) => d.value),
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#28b89960' },
              { offset: 1, color: '#28b89904' }
            ])
          }
        }
      ]
    }
    return option
  }
  if (model.kind === 'stock') {
    const option: EChartsOption = {
      tooltip: { trigger: 'item' },
      legend: { top: '2%', type: 'scroll', left: 'center' },
      color: ['#139888', '#548ccf', '#eda852', '#9577ca', '#7bc5bb', '#70a6b2'],
      series: [
        {
          name: '库存分布',
          type: 'pie',
          radius: ['40%', '70%'],
          avoidLabelOverlap: true,
          center: ['50%', '55%'],
          label: { show: true, formatter: '{b}: {c}' },
          data: model.rows
        }
      ]
    }
    return option
  }

  const categories = model.rows.map((d) => d.name)
  const seriesData = model.rows.map((d) => ({
    value: d.value,
    itemStyle: { color: d.value >= 0 ? COLOR_POS : COLOR_NEG }
  }))

  // 一个简单的换行函数：每 6 个字符换一行，你可以根据实际长度调整
  const wrapLabel = (value: string) => {
    const maxLen = 7 // 每行最多几个字符
    if (!value || value.length <= maxLen) return value
    const lines: string[] = []
    for (let i = 0; i < value.length; i += maxLen) {
      lines.push(value.slice(i, i + maxLen))
    }
    return lines.join('\n') // 用换行符分行
  }

  const option: EChartsOption = {
    tooltip: { trigger: 'item', formatter: '{b}：{c}' },
    grid: { top: 20, left: 10, right: 16, bottom: 8, containLabel: true },
    xAxis: {
      type: 'category',
      data: categories,
      axisLabel: { color: '#708792', fontSize: 13, formatter: (value: string) => wrapLabel(value) },

      axisLine: { lineStyle: { color: '#ccc' } },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisLabel: { color: '#708792' },
      splitLine: { lineStyle: { type: 'dashed', color: '#e3ebed' } }
    },
    series: [
      {
        type: 'bar',
        data: seriesData,
        barMaxWidth: 42,
        label: { show: true, position: 'top', color: '#333', fontWeight: 600, formatter: '{c}' },
        itemStyle: { borderRadius: [4, 4, 0, 0] }
      }
    ]
  }

  return option
}
