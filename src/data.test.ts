import { describe, it, expect } from 'vitest'
import { latest, safeUrl, state, validateSnapshot, comparison, alignedSeries, type Dataset } from './data'
const d: Dataset = { id:'tga', name:'TGA', source:'Treasury', sourceUrl:'https://fiscaldata.treasury.gov/', unit:'十亿美元', note:'', status:'ok', attemptedAt:'2026-12-10T00:00:00Z', lastSuccessAt:'2026-12-10T00:00:00Z', maxAgeDays:5, error:null, points:[{date:'2026-12-09',value:0}], items:[] }
describe('snapshot safety and freshness', () => {
  it('aligns dates with explicit null gaps',()=>expect(alignedSeries([{name:'a',data:[['2026-01-01',1]]},{name:'b',data:[['2026-02-01',2]]}]).series[0].data).toEqual([1,null]))
  it('compares observations without replacing missing with zero',()=>{expect(comparison({...d,points:[]}).delta).toBeUndefined();expect(comparison({...d,points:[{date:'2026-12-01',value:2},{date:'2026-12-02',value:0}]}).delta).toBe(-2)})
  it('uses the balance-sheet snapshot date for future maturities',()=>expect(state({...d,freshnessDate:'2026-09-30',points:[{date:'2050-01-01',value:2}]},Date.parse('2026-12-10'))).toBe('stale'))
  it('preserves zero as a real observation', () => expect(latest(d)?.value).toBe(0))
  it('labels successful but old observations stale', () => expect(state(d,Date.parse('2026-12-16'))).toBe('stale'))
  it('shows failed refreshes with old values as stale', () => expect(state({...d,status:'stale'},Date.parse('2026-12-10'))).toBe('stale'))
  it('never turns missing observations into zero', () => { expect(latest({...d,points:[]})).toBeUndefined(); expect(state({...d,points:[]})).toBe('missing') })
  it('uses collection age for future calendars', () => expect(state({...d,id:'calendar',points:[],lastSuccessAt:'2026-11-01',items:[{title:'CPI',date:'2027-01-01',url:'https://www.bls.gov/'}]},Date.parse('2026-12-10'))).toBe('stale'))
  it('rejects incompatible snapshots and nonfinite values', () => { expect(()=>validateSnapshot({})).toThrow(); expect(()=>validateSnapshot({schemaVersion:1,datasets:[{...d,points:[{date:'2026-01-01',value:NaN}]}]})).toThrow() })
  it('blocks active URLs from remote content', () => { expect(safeUrl('javascript:alert(1)')).toBe('#'); expect(safeUrl('https://www.bls.gov/')).toBe('https://www.bls.gov/') })
})
