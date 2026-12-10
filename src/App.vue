<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import TrendChart from './components/TrendChart.vue'
import MarketChart from './components/MarketChart.vue'
import { latest, safeUrl, state, statusText, validateSnapshot, type Snapshot, type Dataset } from './data'
const snapshot = ref<Snapshot>({ schemaVersion: 1, generatedAt: null, datasets: [] })
const error = ref(''), loading = ref(true), tab = ref('总览'), query = ref(''), category = ref('全部')
const days = 90
const tabs = ['总览','美国流动性','政策与公告','扩展模块','数据来源']
const byId = (id: string) => snapshot.value.datasets.find(d => d.id === id)
const dateText = (v?: string | null) => v ? new Intl.DateTimeFormat('zh-CN', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', hour12:false }).format(new Date(v)) : '尚无成功记录'
const health = computed(() => snapshot.value.datasets.filter(d => state(d) === 'ok').length)
const cards = computed(() => [
  { id:'yields', title:'10 年期美债', tenor:'10Y', tag:'利率' }, { id:'real',title:'10 年期实际利率',tenor:'10Y',tag:'TIPS' },
  { id:'sofr_iorb',title:'SOFR − IORB',tag:'资金利差' }, { id:'rrp',title:'ON RRP',tag:'隔夜逆回购' },
  { id:'srf',title:'SRF',tag:'常备回购' }, { id:'tga',title:'TGA',tag:'财政部账户' }
].map(c => ({ ...c, dataset: byId(c.id), point: latest(byId(c.id), c.tenor) })))
const trends = computed(() => [
  { id:'yields', title:'美国国债收益率', description:'2Y / 5Y / 10Y / 30Y · %', unit:'%', tenors:['2Y','5Y','10Y','30Y'] },
  { id:'real', title:'10 年期实际利率', description:'TIPS · %', unit:'%', tenors:['10Y'] },
  { id:'sofr_iorb', title:'SOFR − IORB', description:'同一生效日利差 · bp', unit:'bp' },
  { id:'srf', title:'SRF 常备回购', description:'隔夜操作接受金额 · 十亿美元', unit:'十亿美元' },
  { id:'rrp', title:'ON RRP 隔夜逆回购', description:'每日接受金额 · 十亿美元', unit:'十亿美元' },
  { id:'tga', title:'TGA 财政部账户', description:'当日收盘余额 · 十亿美元', unit:'十亿美元' },
].map(c => {
  const dataset = byId(c.id)
  const names = c.tenors || [c.title]
  const series = names.map(name => ({ name, data:(dataset?.points || [])
    .filter(p => !c.tenors || p.tenor === name).sort((a,b) => a.date.localeCompare(b.date))
    .slice(-days).map(p => [p.date, p.value] as [string,number]) })).filter(s => s.data.length)
  return {...c,dataset,series}
}))
const markets = [
  {title:'SOX 费城半导体指数',symbol:'NASDAQ:SOX',href:'https://www.tradingview.com/symbols/NASDAQ-SOX/',description:'半导体行业 · 指数点'},
  {title:'NBI 纳斯达克生物科技指数',symbol:'NASDAQ:NBI',href:'https://www.tradingview.com/symbols/NASDAQ-NBI/',description:'生物科技行业 · 指数点'},
  {title:'COMEX 黄金期货',symbol:'COMEX:GC1!',href:'https://www.tradingview.com/symbols/COMEX-GC1!/',description:'近月连续合约 · 美元 / 盎司'},
  {title:'TOPIX 东证指数',symbol:'TSE:TOPIX',href:'https://www.tradingview.com/symbols/TSE-TOPIX/',description:'日本股票市场 · 指数点'},
]
const news = computed(() => snapshot.value.datasets.flatMap(d => d.id === 'calendar' ? [] : d.items).filter(i => (category.value === '全部' || i.category === category.value) && i.title.toLowerCase().includes(query.value.toLowerCase())).sort((a,b)=>b.date.localeCompare(a.date)))
const events = computed(() => (byId('calendar')?.items || []).filter(i => Date.parse(i.date) >= Date.now()-86400000).slice(0,12))
const fedCards = computed(() => ['assets','reserves'].map(tenor => ({ name:tenor === 'assets' ? 'Fed 总资产' : '银行准备金', point:latest(byId('h41'),tenor) })))
function formatted(d?: Dataset, tenor?: string) { const p = latest(d,tenor); return p ? p.value.toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:3}) : '—' }
async function load() {
  loading.value = true; error.value = ''
  try { const r = await fetch(`${import.meta.env.BASE_URL}data/snapshot.json`, { cache:'no-cache' }); if (!r.ok) throw new Error(`数据文件读取失败（${r.status}）`); snapshot.value = validateSnapshot(await r.json()) }
  catch(e) { error.value = e instanceof Error ? e.message : '数据读取失败，请重试' }
  finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <a class="brand" href="#" @click.prevent="tab='总览'"><span class="brand-icon">M</span><span>MACRO<span class="brand-light">MONITOR</span></span></a>
      <div class="workspace-label">个人观察台 <span>01</span></div>
      <nav aria-label="主导航"><button v-for="(t,i) in tabs" :key="t" :class="{active:tab===t}" @click="tab=t"><span class="nav-icon">{{ ['◫','▤','▧','⊞','◎'][i] }}</span>{{t}}</button></nav>
      <div class="sidebar-note"><span class="eyebrow">PUBLIC DATA, CLEAR CONTEXT</span><p>在宏观噪声中，<br>保留一份清晰的观察。</p><small>官方来源 · 静态快照<br>北京时间展示</small></div>
      <div class="sidebar-bottom">MACRO MONITOR <span>v0.1</span></div>
    </aside>
    <main>
      <header class="topbar"><span>个人宏观经济与政策监测</span><div><span class="snapshot-tag">静态数据快照</span><button class="subtle" :disabled="loading" @click="load">{{loading?'读取中…':'重新读取'}}</button></div></header>
      <div class="content">
        <section class="page-heading"><div><div class="eyebrow">YOUR MACRO OBSERVATORY</div><h1>{{tab === '总览' ? '宏观观察，一目了然。' : tab}}</h1><p>追踪利率、美元流动性与政策变化，从可溯源的数据开始。</p></div><div class="snapshot-time"><span>最近采集尝试</span><strong>{{dateText(snapshot.generatedAt)}}</strong><small>以各指标的观测日期为准</small></div></section>
        <div v-if="error" class="alert" role="alert">{{error}} <button @click="load">重试</button></div>
        <div class="healthbar"><span><i></i> 数据状态 <b>{{health}} / {{snapshot.datasets.length}}</b> 项已获取且未超龄</span><span>定时采集可能延迟 · 无实时行情</span></div>

        <template v-if="tab==='总览' || tab==='美国流动性'">
          <section class="metric-grid" aria-label="关键指标"><article v-for="c in cards" :key="c.id" class="metric"><div class="metric-top"><span>{{c.title}}</span><span class="metric-tag">{{c.tag}}</span></div><div class="metric-value">{{formatted(c.dataset,c.tenor)}}<small>{{c.dataset?.unit}}</small></div><div class="metric-meta"><time>{{c.point?.date || '无观测日期'}}</time><span :class="['state',c.dataset ? state(c.dataset) : 'missing']">{{c.dataset ? statusText[state(c.dataset)] : '数据缺失'}}</span></div><a v-if="c.dataset" :href="safeUrl(c.dataset.sourceUrl)" target="_blank" rel="noopener noreferrer">{{c.dataset.source}}</a><details v-if="c.dataset"><summary>统计口径</summary><p>{{c.dataset.note}}</p><p>上次成功：{{dateText(c.dataset.lastSuccessAt)}}</p><p v-if="c.dataset.error">{{c.dataset.error}}</p></details></article></section>
          <section class="chart-grid">
            <article v-for="c in trends" :key="c.id" class="panel">
              <div class="panel-header"><div><h2>{{c.title}}</h2><p>{{c.description}}</p></div><span v-if="c.dataset" :class="['state',state(c.dataset)]">{{statusText[state(c.dataset)]}}</span></div>
              <TrendChart v-if="c.series.length" :series="c.series" :unit="c.unit"/>
              <div v-else class="empty">暂无可用数据</div>
              <div class="panel-footer"><time>{{latest(c.dataset)?.date || '无观测日期'}}</time><a v-if="c.dataset" :href="safeUrl(c.dataset.sourceUrl)" target="_blank" rel="noopener noreferrer">{{c.dataset.source}}</a><a v-if="c.id==='sofr_iorb'" href="https://www.newyorkfed.org/markets/reference-rates/sofr" target="_blank" rel="noopener noreferrer">SOFR 原始数据</a></div>
            </article>
          </section>
          <section class="fed-strip"><div><span class="eyebrow">FED BALANCE SHEET</span><h2>美联储资产负债表</h2><p>H.4.1 · 周三时点值</p></div><div v-for="c in fedCards" :key="c.name"><span>{{c.name}}</span><strong>{{c.point ? c.point.value.toLocaleString('zh-CN') : '—'}} <small>十亿美元</small></strong><time>{{c.point?.date || '数据缺失'}}</time></div><a :href="safeUrl(byId('h41')?.sourceUrl || '')" target="_blank" rel="noopener noreferrer">查看原始发布</a><div class="fed-status"><span v-if="byId('h41')" :class="['state',state(byId('h41')!)]">{{statusText[state(byId('h41')!)]}}</span><small>上次成功 {{dateText(byId('h41')?.lastSuccessAt)}}</small></div></section>
        </template>

        <section v-if="tab==='总览'" class="market-section">
          <div class="section-title"><h2>全球市场</h2><span>交易所行情由 TradingView 提供，可能延迟</span></div>
          <div class="chart-grid"><MarketChart v-for="m in markets" :key="m.symbol" v-bind="m"/></div>
        </section>

        <section v-if="tab==='政策与公告'" class="news-grid">
          <article class="panel"><div class="panel-header"><div><h2>政策与公告</h2><p>保留原始标题，直接阅读官方发布</p></div><span class="count">{{news.length}} 条</span></div><div class="filters"><input v-model="query" placeholder="搜索公告标题" aria-label="搜索公告标题"><select v-model="category" aria-label="公告类别"><option>全部</option><option>货币政策</option><option>H.4.1</option></select></div><div class="news-list"><a v-for="n in news.slice(0,40)" :key="n.url+n.date" :href="safeUrl(n.url)" target="_blank" rel="noopener noreferrer" class="news-item"><div><span class="category">{{n.category}}</span><time>{{n.date.slice(0,10)}}</time></div><h3>{{n.title}}</h3><small>美联储理事会 · 官方原文</small></a><div v-if="!news.length" class="empty">{{query?'没有匹配的公告':'暂无公告；请查看数据来源中的采集状态。'}}</div></div></article>
          <article class="panel calendar"><div class="panel-header"><div><h2>经济日历</h2><p>BLS 发布计划 · 北京时间</p></div><span class="calendar-badge">计划</span></div><div v-if="!events.length" class="empty"><strong>暂无可用的后续日程</strong><p>{{byId('calendar')?.error || '日历尚未获取或已过期'}}</p><a href="https://www.bls.gov/schedule/" target="_blank" rel="noopener noreferrer">查看 BLS 官方日历</a></div><a v-for="e in events" :key="e.date+e.title" :href="safeUrl(e.url)" target="_blank" rel="noopener noreferrer" class="calendar-item"><time>{{dateText(e.date)}}</time><h3>{{e.title}}</h3><small>原始时区：{{e.timeZone}}</small></a><div class="calendar-note">日历仅覆盖 BLS；FOMC、BEA、QRA 和公司财报日程待接入。发布计划可能调整，请以官方公告为准。<p>上次成功：{{dateText(byId('calendar')?.lastSuccessAt)}}</p><span v-if="byId('calendar')" :class="['state',state(byId('calendar')!)]">{{statusText[state(byId('calendar')!)]}}</span></div></article>
        </section>
        <section v-if="tab==='扩展模块'" class="extensions"><div class="section-title"><h2>观察范围，逐步扩展</h2><span>预留模块 · 尚未采集</span></div><div class="extension-grid"><article v-for="m in [{name:'湖南 / 长沙财政',text:'预算决算、转移支付、地方债与财政政策',tag:'地方财政'},{name:'国企整合',text:'资产划转、重组公告与国有资本布局',tag:'政策情报'},{name:'AI 企业 SEC 财报',text:'资本开支、经营现金流与折旧口径',tag:'产业跟踪'}]" :key="m.name"><span class="eyebrow">{{m.tag}}</span><h3>{{m.name}}</h3><p>{{m.text}}</p><span class="pending">待接入</span></article></div></section>
        <section v-if="tab==='数据来源'" class="panel sources"><div class="panel-header"><div><h2>来源与采集记录</h2><p>请求成功不代表数据已更新；超龄记录仍显示为旧数据。</p></div></div><article v-for="d in snapshot.datasets" :key="d.id"><div class="source-title"><h3>{{d.name}}</h3><span :class="['state',state(d)]">{{statusText[state(d)]}}</span></div><p>{{d.note}}</p><dl><dt>来源</dt><dd><a :href="safeUrl(d.sourceUrl)" target="_blank" rel="noopener noreferrer">{{d.source}}</a></dd><dt>最近观测 / 事件日期</dt><dd>{{latest(d)?.date || d.items[0]?.date || '—'}}</dd><dt>上次采集成功</dt><dd>{{dateText(d.lastSuccessAt)}}</dd><dt>本次尝试</dt><dd>{{dateText(d.attemptedAt)}}</dd><dt>采集错误</dt><dd>{{d.error || '无'}}</dd><dt>超龄阈值</dt><dd>{{d.maxAgeDays}} 个自然日</dd></dl></article></section>
        <footer><div><b>MACRO MONITOR</b><p>个人研究观察台 · 非官方产品 · 仅供信息参考</p></div><p>静态快照不会随打开网页自动采集。<br>数据日期、定义与更正以原始发布为准。</p></footer>
        <section class="legal"><h2>数据使用条款与来源声明</h2><p>财政部与美联储理事会数据的再使用依据、限制及核验日期见项目 docs/SOURCES.md。项目未使用机构徽标，不代表获得官方认可。原始数据权利不随项目代码许可改变。</p><p>{{snapshot.datasets.find(d=>d.attribution)?.attribution}}</p><a href="https://www.newyorkfed.org/privacy/termsofuse" target="_blank" rel="noopener noreferrer">纽约联储 Terms of Use</a></section>
      </div>
    </main>
  </div>
</template>
