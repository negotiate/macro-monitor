<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import TrendChart from './TrendChart.vue'
import { comparison, safeUrl, state, statusText, type Dataset } from '../data'
const props=defineProps<{datasets:Dataset[];group:string}>()
const search=ref(''),selected=ref('')
const rows=computed(()=>props.datasets.filter(d=>d.group===props.group && (d.name+' '+d.id).toLowerCase().includes(search.value.toLowerCase())))
const chosen=computed(()=>props.datasets.find(d=>d.id===selected.value && d.group===props.group) || rows.value[0])
watch(()=>props.group,()=>{search.value='';selected.value=props.group==='就业'?'PAYEMS_change':props.group==='通胀'?'PCEPILFE_yoy':''},{immediate:true})
const series=computed(()=>chosen.value ? [{name:chosen.value.name,data:[...chosen.value.points.map(p=>[p.date,p.value] as [string,number|null]),...(chosen.value.missingDates || []).map(date=>[date,null] as [string,number|null])].sort((a,b)=>a[0].localeCompare(b[0]))}] : [])
const fmt=(n?:number)=>n===undefined?'—':n.toLocaleString('zh-CN',{maximumFractionDigits:3})
const stats=computed(()=>new Map(props.datasets.filter(d=>d.group===props.group).map(d=>[d.id,comparison(d)])))
const summary=(d:Dataset)=>stats.value.get(d.id) || comparison(d)
const industries=['USMINE','USCONS','MANEMP','USTPU','USINFO','USFIRE','USPBS','USEHS','USLAH','USSERV','USGOVT']
const payroll=computed(()=>props.datasets.find(d=>d.id==='PAYEMS_change'))
const payrollSeries=computed(()=>['PAYEMS_change','PAYEMS_ma3'].map(id=>props.datasets.find(d=>d.id===id)).filter((d):d is Dataset=>!!d).map(d=>({name:d.name,data:d.points.map(p=>[p.date,p.value] as [string,number])})))
const contribution=computed(()=>{
 const dates=payroll.value?.points.map(p=>p.date).sort().slice(-2) || []
 return dates.map(date=>({name:date,data:industries.map(id=>{
  const d=props.datasets.find(d=>d.id===id+'_change');const p=d?.points.find(p=>p.date===date)
  return p ? [d!.name.replace(' · 月新增',''),p.value] as [string,number] : null
 }).filter((p):p is [string,number]=>p!==null)}))
})
const auction=computed(()=>props.datasets.find(d=>d.id==='auctions'))
const share=(r:Record<string,string|number|null>,key:string)=>typeof r[key]==='number' && typeof r.competitiveAccepted==='number' && r.competitiveAccepted>0 ? fmt(r[key]/r.competitiveAccepted*100)+'%' : '—'
</script>
<template>
 <section v-if="group==='就业'" class="chart-grid">
  <article class="panel"><div class="panel-header"><div><h2>新增非农与 3 个月均值</h2><p>千人 · 季调 · 相邻月份增量</p></div></div><TrendChart v-if="payrollSeries.some(s=>s.data.length)" :series="payrollSeries" unit="千人"/><div v-else class="empty">非农数据缺失</div></article>
  <article class="panel"><div class="panel-header"><div><h2>各行业新增就业贡献</h2><p>非农最近两个月 · 千人 · 缺失行业保留空缺</p></div></div><TrendChart v-if="contribution.some(s=>s.data.length)" :series="contribution" unit="千人" bar/><div v-else class="empty">行业数据缺失</div></article>
 </section>
 <article v-if="chosen" class="panel selected-metric">
  <div class="panel-header"><div><h2>{{chosen.name}}</h2><p>{{chosen.unit || '单位待核验'}} · {{chosen.metadata?.frequency || '派生 / 官方原频率'}} · {{chosen.metadata?.seasonalAdjustment || '口径见说明'}}</p></div><span :class="['state',state(chosen)]">{{statusText[state(chosen)]}}</span></div>
  <div v-if="chosen.points.length && !chosen.asOf" class="metric-summary"><strong>{{fmt(summary(chosen).current?.value)}}</strong><span>上期 {{fmt(summary(chosen).previous?.value)}}（{{summary(chosen).previous?.date || '缺失'}}）</span><span>变化 {{fmt(summary(chosen).delta)}}</span><span>{{chosen.kind==='forecast'?'预测所属期':'观测'}} {{summary(chosen).current?.date || '缺失'}}</span></div>
  <p v-if="chosen.kind==='forecast'" class="metric-summary">模型预测 · 仅当前公开预测期，未构造历史预测。预测更新：{{chosen.freshnessDate}}</p><p v-if="chosen.asOf" class="metric-summary">余额快照截至 {{chosen.asOf}}；图表显示此后所选时间范围的到期面值，非连续时间序列。</p>
  <TrendChart v-if="chosen.points.length" :series="series" :unit="chosen.unit" :forward-from="chosen.asOf"/><div v-else-if="chosen.items.length" class="news-list"><a v-for="item in chosen.items.slice(0,20)" :key="item.url+item.date" class="news-item" :href="safeUrl(item.url)" target="_blank" rel="noopener noreferrer"><time>{{item.date.slice(0,10)}}</time><h3>{{item.title}}</h3></a></div><div v-else class="empty">{{chosen.error || '暂无可用数据'}}</div>
  <div class="panel-footer"><p>{{chosen.note}}</p><a :href="safeUrl(chosen.sourceUrl)" target="_blank" rel="noopener noreferrer">{{chosen.id}} · 原始来源</a><span>官方发布计划：{{chosen.metadata?.releaseDate || '未提供 / 未核验'}}<small v-if="chosen.metadata?.releaseBasis"> · {{chosen.metadata.releaseBasis}}</small></span><span>来源更新时间：{{chosen.metadata?.sourceUpdatedAt || '—'}}</span></div>
 </article>
 <section class="panel metric-table"><div class="panel-header"><div><h2>{{group}}指标</h2><p>点击指标切换趋势图。变化为原单位之差；百分比指标的差值为百分点。空值以 — 标记。</p></div><input v-model="search" aria-label="搜索指标" placeholder="搜索名称 / 序列 ID"></div><div class="table-scroll"><table><thead><tr><th>指标</th><th>最新值</th><th>上期值</th><th>变化</th><th>单位 / 季调 / 频率</th><th>观测日期</th><th>状态</th></tr></thead><tbody><tr v-for="d in rows" :key="d.id" :class="{selected:d.id===chosen?.id}"><td><button @click="selected=d.id">{{d.name}}<small>{{d.id}}</small></button></td><td>{{d.asOf ? '见到期结构' : fmt(summary(d).current?.value)}}</td><td>{{d.asOf ? '—' : fmt(summary(d).previous?.value)}}</td><td>{{d.asOf ? '—' : fmt(summary(d).delta)}}</td><td>{{d.unit || '待核验'}}<small>{{d.metadata?.seasonalAdjustment}} · {{d.metadata?.frequency}}</small></td><td>{{d.asOf || summary(d).current?.date || '—'}}</td><td><span :class="['state',state(d)]">{{statusText[state(d)]}}</span><small v-if="d.error">{{d.error}}</small></td></tr></tbody></table></div></section>
 <section v-if="group==='财政与美债'" class="panel metric-table"><div class="panel-header"><div><h2>国债拍卖及投标分配</h2><p>金额为美元；间接投标者与一级交易商份额分母为竞争性接受金额，空字段不推算。{{auction?.error}}</p></div></div><div class="table-scroll"><table><thead><tr><th>拍卖日 / CUSIP</th><th>期限</th><th>发行 / 到期</th><th>发行公告金额</th><th>投标倍数</th><th>间接获配比例</th><th>交易商获配比例</th></tr></thead><tbody><tr v-for="(r,i) in auction?.records?.slice(0,40) || []" :key="i"><td>{{r.auction_date}}<small>{{r.cusip}}</small></td><td>{{r.security_term}}</td><td>{{r.issue_date}}<small>{{r.maturity_date}}</small></td><td>{{fmt(typeof r.offeringAmount==='number'?r.offeringAmount:undefined)}}</td><td>{{r.bidToCover ?? '—'}}</td><td>{{share(r,'indirectAccepted')}}</td><td>{{share(r,'dealerAccepted')}}</td></tr></tbody></table></div></section>
</template>
