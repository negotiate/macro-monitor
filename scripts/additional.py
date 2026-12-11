"""Additional official publication schedules and Cleveland Fed model nowcasts."""
import calendar
import json
import re
from datetime import date,datetime,timedelta
from functools import lru_cache
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

ET=ZoneInfo('America/New_York')
FED_URL='https://www.federalreserve.gov/data/releaseschedule.htm'
NY_URL='https://www.newyorkfed.org/research/calendars/nationalecon_cal'
CLE_URL='https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting'
CAPTIONS={'mom':'Inflation, month-over-month percent change','yoy':'Inflation, year-over-year percent change','quarter':'Quarterly annualized percent change'}
MEASURES={'cpi':('CPI',1),'core_cpi':('核心 CPI',2),'pce':('PCE',3),'core_pce':('核心 PCE',4)}

def parse_fed_calendar(raw,today):
    from collect import text
    items=[]
    for row in json.loads(raw)['events']:
        if not row.get('month') or not row.get('days'):continue
        month=row['month'];title=text(row['title']);hour=row.get('time','').strip()
        for day in row['days'].split(','):
            d=date.fromisoformat(f'{month}-{int(day):02}')
            if d<today-timedelta(days=90) or d>today+timedelta(days=370):continue
            dt=datetime.strptime(f'{d} {hour.replace(".","")}', '%Y-%m-%d %I:%M %p').replace(tzinfo=ET).isoformat() if hour else d.isoformat()
            items.append(dict(date=dt,title=title,url=FED_URL,category='Fed 统计发布',allDay=not bool(hour),timeZone='America/New_York'))
    return items

def fed_calendar():
    from collect import fetch
    return {'items':parse_fed_calendar(fetch('https://www.federalreserve.gov/data/statcalendar.json'),datetime.now(ET).date())}

def parse_ny_calendar(raw):
    from collect import text
    html=raw.decode('utf-8-sig');items=[]
    header=re.search(r'class="ts-data-table-head"[^>]*>\s*<div[^>]*>([A-Za-z]+ \d{4})</div>',html)
    if not header:raise ValueError('NY Fed calendar month missing')
    month=datetime.strptime(header[1],'%B %Y')
    table=re.search(r'<table class="research-table-1col greyborder".*?</table>',html,re.S)
    if not table:raise ValueError('NY Fed calendar table missing')
    for day,body in re.findall(r'<div>\s*(\d{1,2})\s*<br\s*/?>\s*<br\s*/?>\s*<span class="ts-accordion-content">(.*?)</span>',table[0],re.S):
        d=month.replace(day=int(day))
        for href,label,hour,minute in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>(?:(?!<a\b).)*?\((\d{1,2}):(\d{2})\)',body,re.S):
            url=urljoin(NY_URL,href)
            if not url.startswith('https://'):url=NY_URL
            items.append(dict(date=d.replace(hour=int(hour),minute=int(minute),tzinfo=ET).isoformat(),title=text(label),url=url,category='NY Fed 日历',timeZone='America/New_York'))
    if not items:raise ValueError('NY Fed calendar events missing')
    next_match=re.search(r'href="(/research/calendars/[^"<>]+)"[^>]*>NEXT MONTH',html)
    return items,urljoin(NY_URL,next_match[1]) if next_match else None

def ny_calendar():
    from collect import fetch
    items=[];url=NY_URL;seen=set()
    # Follow only published same-site next-month links, never speculate dates.
    for _ in range(3):
        if not url or url in seen:break
        seen.add(url)
        try: current,url=parse_ny_calendar(fetch(url));items+=current
        except Exception:
            if not items:raise
            break
    return {'items':sorted({(i['date'],i['title']):i for i in items}.values(),key=lambda i:i['date'])}

def parse_nowcasts(raw,today):
    from collect import number,text
    html=raw.decode('utf-8-sig');result={}
    for caption,body in re.findall(r'<caption>(.*?)</caption>.*?<tbody>(.*?)</tbody>',html,re.S):
        if text(caption) not in CAPTIONS.values():continue
        mode=next(k for k,v in CAPTIONS.items() if v==text(caption))
        data={k:[] for k in MEASURES};updates=[]
        for row in re.findall(r'<tr>(.*?)</tr>',body,re.S):
            cells=[text(x) for x in re.findall(r'<td[^>]*>(.*?)</td>',row,re.S)]
            if len(cells)!=6:raise ValueError('unexpected nowcast table shape')
            if mode=='quarter':
                y,q=re.fullmatch(r'(\d{4}):Q([1-4])',cells[0]).groups();period=date(int(y),(int(q)-1)*3+1,1)
            else:period=datetime.strptime(cells[0],'%B %Y').date()
            m,d=map(int,cells[5].split('/'));updated=date(today.year,m,d)
            if updated>today:updated=date(today.year-1,m,d)
            if (today-updated).days>45:raise ValueError('nowcast update date uncertain')
            updates.append(updated.isoformat())
            for k,(_,col) in MEASURES.items():
                if cells[col]=='':continue  # Already officially released; not a zero nowcast.
                data[k].append(dict(date=period.isoformat(),value=number(cells[col])))
        result[mode]=(data,max(updates))
    if set(result)!=set(CAPTIONS):raise ValueError('nowcast tables missing')
    return result

@lru_cache(maxsize=1)
def nowcast_rows():
    from collect import fetch
    return parse_nowcasts(fetch(CLE_URL),datetime.now(ET).date())

def nowcast(mode,key):
    data,updated=nowcast_rows()[mode]
    sa='季调' if mode!='yoy' or 'pce' in key else '未季调'
    frequency='Quarterly' if mode=='quarter' else 'Monthly'
    metadata=dict(seriesId=f'nowcast_{mode}_{key}',originalUnit='%',frequency=frequency,seasonalAdjustment=sa,sourceUpdatedAt=updated,releaseDate=None,rights='Cleveland Fed 非商业个人/教育使用并注明来源',rightsUrl='https://www.clevelandfed.org/privacy',access='官方预测表')
    if not data[key]:
        return {'unavailableReason':'官方已公布对应实际统计或暂无该期模型预测；不以零值填充。','metadata':metadata}
    return dict(points=sorted(data[key],key=lambda p:p['date']),freshnessDate=updated,metadata=metadata,attribution='Federal Reserve Bank of Cleveland, Inflation Nowcasting. Noncommercial personal research; model estimates, not official inflation releases.')

def sources():
    out=[('calendar_fed','Fed 统计发布日历','美国联储理事会',FED_URL,'',7,'官方 statcalendar.json；原始时间为美国东部时区；无时刻的发布仅显示日期。',fed_calendar),
        ('calendar_ny','NY Fed 经济指标日历','纽约联储',NY_URL,'',7,'官方当前及下一月明确日程；原始美国东部时区，时间可能调整。',ny_calendar)]
    for mode,label in [('mom','环比'),('yoy','同比'),('quarter','季折年率')]:
        for key,(name,_) in MEASURES.items():
            out.append((f'nowcast_{mode}_{key}',f'Nowcast {name} · {label}','克利夫兰联储',CLE_URL,'%',5,'模型预测，不是 BLS/BEA 实际值；观测日期为预测所属月/季度，来源更新时间另列，空白表示实际已发布或暂无预测。',lambda mode=mode,key=key:nowcast(mode,key)))
    return out
