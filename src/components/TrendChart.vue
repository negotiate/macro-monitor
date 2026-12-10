<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { alignedSeries } from '../data'
import * as echarts from 'echarts/core'
import { LineChart, BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, AriaComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([LineChart, BarChart, GridComponent, TooltipComponent, LegendComponent, AriaComponent, CanvasRenderer])
const props = defineProps<{ series: { name: string; data: [string, number|null][] }[]; unit: string; bar?: boolean; forwardFrom?: string }>()
const months=ref(12)
const ranges=[6,12,36,60,120,240]
const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | undefined
let observer: ResizeObserver | undefined
function draw() {
  const end=props.series.flatMap(s=>s.data.map(p=>p[0])).sort().at(-1)
  const cutoff=new Date((end || '2000-01-01').slice(0,10)+'T00:00:00Z'); cutoff.setUTCMonth(cutoff.getUTCMonth()-months.value)
  const forwardEnd=new Date((props.forwardFrom || '2000-01-01')+'T00:00:00Z');forwardEnd.setUTCMonth(forwardEnd.getUTCMonth()+months.value)
  const filtered=props.bar ? props.series : props.series.map(s=>({...s,data:s.data.filter(p=>props.forwardFrom ? p[0]>=props.forwardFrom && Date.parse(p[0])<=forwardEnd.getTime() : Date.parse(p[0])>=cutoff.getTime())}))
  const aligned=alignedSeries(filtered)
  chart?.setOption({ animation: false, aria: { enabled: true }, color: ['#3267db','#19a896','#a17ad0','#d99a2c'],
    tooltip: { trigger: 'axis', renderMode: 'richText' }, legend: { bottom: 0, textStyle: { color: '#67758a' } },
    grid: { left: props.bar ? 155 : 58, right: 24, top: 25, bottom: 65 },
    xAxis: props.bar ? { type:'value',name:props.unit,splitLine:{lineStyle:{color:'#edf1f6'}} } : { type: 'category', data: aligned.dates, axisLine: { lineStyle: { color: '#dce3ed' } }, axisLabel: { color: '#67758a' }, boundaryGap:false },
    yAxis: props.bar ? { type:'category',data:aligned.dates,axisLabel:{color:'#67758a',fontSize:11},axisLine:{lineStyle:{color:'#dce3ed'}} } : { type: 'value', name: props.unit, scale: true, splitLine: { lineStyle: { color: '#edf1f6' } }, axisLabel: { color: '#67758a' } },
    series: aligned.series.map(s => ({ name: s.name, type: props.bar ? 'bar' : 'line', showSymbol: s.data.length === 1, connectNulls: false, symbolSize: 7, lineStyle: { width: 2.5 }, data: s.data }))
  }, true)
}
onMounted(() => { chart = echarts.init(el.value!); draw(); observer = new ResizeObserver(() => chart?.resize()); observer.observe(el.value!) })
watch(() => props.series, draw, { deep: true })
watch(months,draw)
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
</script>
<template><div v-if="!bar" class="range-controls" aria-label="历史范围"><button v-for="n in ranges" :key="n" :class="{selected:months===n}" @click="months=n">{{forwardFrom?'未来':''}}{{n===6?'6个月':n/12+'年'}}</button><small>{{forwardFrom ? '截至 ' + forwardFrom + ' 的余额结构' : '截至最新观测 · 以可用历史为限'}}</small></div><div ref="el" :class="['chart',{'industry-chart':bar}]" role="img" :aria-label="`${series.map(s => s.name).join('、')}趋势图，单位${unit}`"></div></template>
