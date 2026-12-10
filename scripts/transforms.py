"""Deterministic calculations, with exact calendar lags and bounded backward alignment."""
from datetime import date, timedelta
import calendar
from statistics import mean

def month_before(d, n):
    y,m,day=map(int,d.split('-')); index=y*12+m-1-n
    y,m=divmod(index,12); m+=1
    return f'{y:04}-{m:02}-{min(day,calendar.monthrange(y,m)[1]):02}'

def lagged(points, months=1, rate=False, annual=False):
    values={p['date']:p['value'] for p in points}
    out=[]
    for p in points:
        prev=values.get(month_before(p['date'],months))
        if prev is None or (rate and prev==0): continue
        v=((p['value']/prev)**(12/months if annual else 1)-1)*100 if rate else p['value']-prev
        out.append(dict(date=p['date'],value=v))
    return out

def moving(points,n):
    # No partial-window averages. Missing calendar months break monthly averages.
    return [dict(date=p['date'],value=mean(x['value'] for x in points[i-n+1:i+1]))
            for i,p in enumerate(points) if i>=n-1]

def align_subtract(a,b,c,scale_a=1,scale_b=1,scale_c=1,max_days=3):
    out=[]
    b=sorted(b,key=lambda p:p['date']);c=sorted(c,key=lambda p:p['date'])
    for p in a:
        rows=[]
        for series in (b,c):
            found=next((r for r in reversed(series) if r['date']<=p['date']),None)
            if not found or (date.fromisoformat(p['date'])-date.fromisoformat(found['date'])).days>max_days:break
            rows.append(found)
        if len(rows)==2:
            out.append(dict(date=p['date'],value=p['value']*scale_a-rows[0]['value']*scale_b-rows[1]['value']*scale_c,
                            componentDates=[p['date'],rows[0]['date'],rows[1]['date']]))
    return out

def derived(datasets,now):
    by={d['id']:d for d in datasets};out=[]
    def add(sid,name,parents,points,unit,note,group):
        deps=[by[p] for p in parents if p in by]
        stale=any(p['status']!='ok' for p in deps)
        dates={p['date'] for p in points};first=min(dates,default='9999');last=max(dates,default='0000')
        # Respect the first operand's calendar when dependencies have different frequencies.
        missing=sorted({p['date'] for d in deps[:1] for p in d['points'] if first<=p['date']<=last and p['date'] not in dates} | {date for d in deps[:1] for date in d.get('missingDates',[]) if first<=date<=last})
        out.append(dict(id=sid,name=name,group=group,kind='derived',source='本项目计算',sourceUrl=deps[0]['sourceUrl'] if deps else 'https://fred.stlouisfed.org/',unit=unit,note=note,
                        status=('stale' if stale else 'ok') if points else 'missing',attemptedAt=now,
                        lastSuccessAt=min((p['lastSuccessAt'] for p in deps if p.get('lastSuccessAt')),default=None),
                        maxAgeDays=max((p['maxAgeDays'] for p in deps),default=75),error='依赖数据缺失或采集失败' if stale or not points else None,
                        points=points,items=[],missingDates=missing,dependencies=parents,releaseDate=None,
                        metadata={**deps[0]['metadata'],'seriesId':sid,'originalUnit':unit,'title':name} if deps and deps[0].get('metadata') else None,
                        attribution='; '.join(d.get('attribution',d['source']) for d in deps)))
    for d in datasets:
        sid=d['id'];points=d['points'];kind=d.get('kind');group=d.get('group','美国流动性')
        if kind in ('price','nsa_price','wage'):
            modes=[('yoy','同比',12,False)]
            if kind=='price':modes += [('mom','环比',1,False),('ann3','3 个月折年率',3,True),('ann6','6 个月折年率',6,True)]
            for suffix,label,n,annual in modes:
                add(sid+'_'+suffix,d['name']+' · '+label,[sid],lagged(points,n,True,annual),'%',f'(本期指数 / {n} 个月前指数) 的'+('12/n 次方减 1' if annual else '比值减 1')+'，乘 100；缺月不跨期。季调同比与官方未季调同比需区别。',group)
        if kind in ('employment','industry'):
            changes=lagged(points)
            add(sid+'_change',d['name']+' · 月新增',[sid],changes,d['unit'],'相邻月份就业总量之差；当月、上月及差值可比较，缺月不替代。',group)
            if sid=='PAYEMS':
                # Exact three consecutive calendar-month changes.
                vals={p['date']:p['value'] for p in changes}
                avg=[dict(date=p['date'],value=mean([p['value'],vals[month_before(p['date'],1)],vals[month_before(p['date'],2)]])) for p in changes if month_before(p['date'],1) in vals and month_before(p['date'],2) in vals]
                add('PAYEMS_ma3','非农新增 · 3 个月均值',[sid],avg,d['unit'],'完整连续 3 月就业增量均值。',group)
        if sid in ('WALCL','WRESBAL','TREAST','WSHOMCB','WPC','DPSACBW027SBOG','TOTBKCR'):
            vals={p['date']:p['value'] for p in points}
            for weeks in (4,13):
                delta=[dict(date=p['date'],value=p['value']-vals[(date.fromisoformat(p['date'])-timedelta(weeks=weeks)).isoformat()]) for p in points if (date.fromisoformat(p['date'])-timedelta(weeks=weeks)).isoformat() in vals]
                add(f'{sid}_w{weeks}',d['name']+f' · {weeks} 周变化',[sid],delta,d['unit'],'严格同星期日期相减，缺失不填零。',group)
    for rate in ('EFFR','SOFR'):
        a=by.get(rate,{}).get('points',[]);b={p['date']:p['value'] for p in by.get('IORB',{}).get('points',[])}
        points=[dict(date=p['date'],value=(p['value']-b[p['date']])*100) for p in a if p['date'] in b]
        sid=rate+'_spread'
        add(sid,rate+' − IORB',[rate,'IORB'],points,'bp','同一生效日匹配，百分数之差乘 100。','美国流动性')
        for n in (5,20):add(sid+f'_ma{n}',rate+f' − IORB · {n} 交易日均线',[rate,'IORB'],moving(points,n),'bp','最近完整交易观测窗口；非自然日均线。','美国流动性')
    def pts(sid):return by.get(sid,{}).get('points',[])
    # WALCL and WDTGAL are millions, RRPONTSYD billions.
    net=align_subtract(pts('WALCL'),pts('WDTGAL'),pts('RRPONTSYD'),.001,.001,1)
    add('net_liquidity','净流动性代理',['WALCL','WDTGAL','RRPONTSYD'],net,'十亿美元','Fed 总资产 − 周三 TGA − ON RRP。向后匹配最多 3 天，保留分量日期；不等同流入股市的资金。','美国流动性')
    return out
