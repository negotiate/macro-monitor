<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, AriaComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([LineChart, GridComponent, TooltipComponent, LegendComponent, AriaComponent, CanvasRenderer])
const props = defineProps<{ series: { name: string; data: [string, number][] }[]; curve?: boolean; unit: string }>()
const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | undefined
let observer: ResizeObserver | undefined
function draw() {
  chart?.setOption({ animation: false, aria: { enabled: true }, color: ['#3267db','#19a896','#a17ad0','#d99a2c'],
    tooltip: { trigger: 'axis', renderMode: 'richText' }, legend: { bottom: 0, textStyle: { color: '#67758a' } },
    grid: { left: 58, right: 24, top: 25, bottom: 65 },
    xAxis: { type: 'category', data: [...new Set(props.series.flatMap(s => s.data.map(p => p[0])))].sort((a,b) => props.curve ? parseFloat(a)-parseFloat(b) : a.localeCompare(b)), axisLine: { lineStyle: { color: '#dce3ed' } }, axisLabel: { color: '#67758a' }, boundaryGap: false },
    yAxis: { type: 'value', name: props.unit, scale: true, splitLine: { lineStyle: { color: '#edf1f6' } }, axisLabel: { color: '#67758a' } },
    series: props.series.map(s => ({ name: s.name, type: 'line', showSymbol: !!props.curve, connectNulls: false, symbolSize: 7, lineStyle: { width: 2.5 }, data: s.data }))
  }, true)
}
onMounted(() => { chart = echarts.init(el.value!); draw(); observer = new ResizeObserver(() => chart?.resize()); observer.observe(el.value!) })
watch(() => props.series, draw, { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
</script>
<template><div ref="el" class="chart" role="img" :aria-label="`${series.map(s => s.name).join('、')}趋势图，单位${unit}`"></div></template>
