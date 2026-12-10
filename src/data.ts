export interface Point { date: string; value: number; tenor?: string }
export interface Item { title: string; date: string; url: string; category?: string; timeZone?: string }
export interface Dataset {
  id: string; name: string; source: string; sourceUrl: string; unit: string; note: string;
  status: 'ok' | 'stale' | 'missing'; attemptedAt: string; lastSuccessAt: string | null;
  error: string | null; maxAgeDays: number; points: Point[]; items: Item[]; attribution?: string
}
export interface Snapshot { schemaVersion: 1; generatedAt: string | null; datasets: Dataset[] }
export function state(d: Dataset, now = Date.now()) {
  if (!d.points.length && !d.items.length) return 'missing'
  if (d.status !== 'ok') return 'stale'
  const dates = [...d.points.map(p => p.date), ...d.items.map(p => p.date)].sort()
  // Calendar freshness refers to collection time, not the date of a future event.
  const date = d.id === 'calendar' ? d.lastSuccessAt : dates.at(-1)
  return !date || now - Date.parse(date) > d.maxAgeDays * 86400000 ? 'stale' : 'ok'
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
