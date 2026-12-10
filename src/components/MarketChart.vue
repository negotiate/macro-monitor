<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'

const props = defineProps<{ title: string; symbol: string; href: string; description: string }>()
const host = ref<HTMLDivElement>()
const unavailable = ref(false)
let script: HTMLScriptElement | undefined
let timeout: ReturnType<typeof setTimeout> | undefined

onMounted(() => {
  if (!host.value) return
  script = document.createElement('script')
  script.type = 'text/javascript'
  script.async = true
  script.src = 'https://s3.tradingview.com/external-embedding/embed-widget-mini-symbol-overview.js'
  script.textContent = JSON.stringify({
    symbol: props.symbol,
    width: '100%',
    height: '100%',
    locale: 'zh_CN',
    dateRange: '3M',
    colorTheme: 'light',
    isTransparent: false,
    autosize: true,
  })
  script.onerror = () => { unavailable.value = true }
  script.onload = () => { if (timeout) clearTimeout(timeout) }
  timeout = setTimeout(() => { unavailable.value = true }, 18000)
  host.value.appendChild(script)
})

onBeforeUnmount(() => {
  if (timeout) clearTimeout(timeout)
  if (script) script.remove()
})
</script>

<template>
  <article class="panel market-panel">
    <div class="panel-header"><div><h2>{{title}}</h2><p>{{description}}</p></div><span class="metric-tag">{{symbol}}</span></div>
    <div v-if="unavailable" class="market-unavailable">行情组件无法连接，<a :href="href" target="_blank" rel="noopener noreferrer">查看原始行情</a>。</div>
    <div v-show="!unavailable" ref="host" class="tradingview-widget-container market-widget">
      <div class="tradingview-widget-container__widget"></div>
      <div class="tradingview-widget-copyright"><a :href="href" rel="noopener nofollow noreferrer" target="_blank"><span class="blue-text">{{title}} 行情</span></a> by TradingView</div>
    </div>
    <div class="panel-footer"><span>TradingView · 数据可能延迟</span><a :href="href" target="_blank" rel="noopener noreferrer">查看行情原页</a></div>
  </article>
</template>
