export interface Point { date: string; value: number; tenor?: string; componentDates?: string[] }
export interface Item { title: string; date: string; url: string; category?: string; timeZone?: string; allDay?: boolean }
export interface Dataset {
  id: string; name: string; source: string; sourceUrl: string; unit: string; note: string;
  status: 'ok' | 'stale' | 'missing'; attemptedAt: string; lastSuccessAt: string | null;
  error: string | null; maxAgeDays: number; points: Point[]; items: Item[]; attribution?: string;
  group?: string; kind?: string; missingDates?: string[]; records?: Record<string, string | number | null>[]; freshnessDate?: string; asOf?: string;
  metadata?: { seriesId: string; originalUnit: string; frequency: string; seasonalAdjustment: string; sourceUpdatedAt: string; releaseDate: string | null; releaseBasis?: string; releaseSourceUrl?: string; rights: string; rightsUrl: string; access?: string };
}
export interface Snapshot { schemaVersion: 1; generatedAt: string | null; datasets: Dataset[]; officialLinks?: {name:string; group:string;url:string;reason:string}[] }
export function state(d: Dataset, now = Date.now()) {
  if (!d.points.length && !d.items.length) return 'missing'
  if (d.status !== 'ok') return 'stale'
  const dates = [...d.points.map(p => p.date), ...d.items.map(p => p.date)].sort()
  // Calendar freshness refers to collection time, not the date of a future event.
  const date = d.id.startsWith('calendar') ? d.lastSuccessAt : d.freshnessDate || dates.at(-1)
  return !date || now - Date.parse(date) > d.maxAgeDays * 86400000 ? 'stale' : 'ok'
}
export function comparison(d: Dataset) {
  const points=[...d.points].sort((a,b)=>a.date.localeCompare(b.date))
  const current=points.at(-1), previous=points.at(-2)
  return { current,previous,delta: current && previous ? current.value-previous.value : undefined }
}
export function alignedSeries(series: {name:string;data:[string,number|null][]}[]) {
  const dates=[...new Set(series.flatMap(s=>s.data.map(p=>p[0])))].sort()
  return { dates, series:series.map(s=> { const values=new Map(s.data); return {name:s.name,data:dates.map(date=>values.get(date) ?? null)} }) }
}
export const statusText = { ok: '已获取', stale: '旧数据 / 待更新', missing: '数据缺失' }
export function latest(d?: Dataset, tenor?: string) {
  return d?.points.filter(p => !tenor || p.tenor === tenor).sort((a,b) => a.date.localeCompare(b.date)).at(-1)
}
export function safeUrl(url: string) { try { return new URL(url).protocol === 'https:' ? url : '#' } catch { return '#' } }
export function validateSnapshot(value: unknown): Snapshot {
  const s = value as Snapshot
  if (s?.schemaVersion !== 1 || !Array.isArray(s.datasets)) throw new Error('数据文件格式不受支持')
  for (const d of s.datasets) {
    if (!d.id || !Array.isArray(d.points) || !Array.isArray(d.items) || !['ok','stale','missing'].includes(d.status)) throw new Error('数据结构不完整')
    if (d.points.some(p => !Number.isFinite(p.value) || !Number.isFinite(Date.parse(p.date)))) throw new Error('数据含无效观测值')
  }
  return s
}
