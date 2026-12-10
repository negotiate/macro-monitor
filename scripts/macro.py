"""Extended official collectors. No key or licensed observations are embedded in outputs."""
import csv
import io
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode
import os
from functools import lru_cache

from catalog import CATALOG, OFFICIAL_LINKS

class Unavailable(Exception):
    pass

def parse_fred_metadata(raw, sid):
    from collect import text
    html = raw.decode('utf-8-sig')
    def field(pattern):
        m = re.search(pattern, html, re.S)
        if not m: raise ValueError('FRED metadata changed')
        return text(m[1])
    unit = field(r'class="series-meta-value-units">(.*?)</span>')
    identity=field(r'name="citation_short_title" content="([^"]+)"')
    if identity!=sid:raise ValueError('FRED series identity mismatch')
    frequency = field(r'class="series-meta-value-frequency">(.*?)</span>')
    block = html[html.find('id="series-meta-row"'):]
    adjustment = re.search(r'Not Seasonally Adjusted|Seasonally Adjusted Annual Rate|Seasonally Adjusted', text(block))
    if not adjustment: raise ValueError('seasonal metadata missing')
    updated = field(r'class="series-meta-updated-date[^\"]*">(.*?)</span>')
    title = field(r'<title>(.*?)</title>')
    # A generic copyright banner is present even on public-domain BLS data.
    # Only the per-series rights tag is used, never that banner.
    tags=re.findall(r'<meta name="series-tag" content="([^"]+)"',html)
    rights = next((label for label in ('Public Domain: Citation Requested','Copyrighted: Citation Required','Copyrighted: Pre-Approval Required') if label.lower() in [t.lower() for t in tags]),'需核验再分发许可')
    public = rights in ('Public Domain: Citation Requested','Copyrighted: Citation Required')
    publisher=field(r'Source:.*?<a[^>]*>(.*?)</a>')
    return dict(seriesId=sid, originalUnit=unit, frequency=frequency, seasonalAdjustment=adjustment[0],
                sourceUpdatedAt=updated, releaseDate=None, title=title,
                publisher=publisher, rights=rights,
                rightsUrl='https://fred.stlouisfed.org/series/'+sid,
                verifiedAt=datetime.now(timezone.utc).isoformat(), public=public)

def parse_fred_csv(raw, sid):
    from collect import number
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not reader.fieldnames or sid not in reader.fieldnames: raise ValueError('CSV series mismatch')
    points, missing = [], []
    for r in reader:
        date = r.get('observation_date') or r.get('DATE')
        datetime.fromisoformat(date)
        if r[sid] in ('', '.', 'NA'):
            missing.append(date)
        else: points.append(dict(date=date, value=number(r[sid])))
    if not points: raise ValueError('no observations')
    return dict(points=points, missingDates=missing)

def fred(entry):
    from collect import fetch
    sid=entry['id']
    metadata=parse_fred_metadata(fetch('https://fred.stlouisfed.org/series/'+sid),sid)
    if not metadata.pop('public'):
        return dict(points=[], metadata=metadata, unavailableReason='该序列未获公开再分发授权（需预先许可或许可标签未知）；保留官方链接。')
    key=os.getenv('FRED_API_KEY')
    if key:
        # Request credentials never enter exceptions, logs or snapshots.
        params=dict(series_id=sid,api_key=key,file_type='json',observation_start='2004-01-01')
        response=json.loads(fetch('https://api.stlouisfed.org/fred/series/observations?'+urlencode(params)))
        rows=response['observations']
        raw='observation_date,'+sid+'\n'+'\n'.join(r['date']+','+r['value'] for r in rows)
        payload=parse_fred_csv(raw.encode(),sid)
        metadata['access']='FRED API'
    else:
        payload=parse_fred_csv(fetch('https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode(dict(id=sid,cosd='2004-01-01'))),sid)
        metadata['access']='FRED 官方 CSV（无密钥）'
    payload['metadata']=metadata
    payload['unit']=metadata['originalUnit']
    payload['source']=metadata['publisher']+' via FRED'
    payload['attribution']=metadata['publisher']+', '+metadata['title']+' ['+sid+'], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/'+sid+'. Derived calculations by Macro Monitor.'
    return payload

def sources():
    return [(e['id'],e['name'],'FRED / 原始发布机构','https://fred.stlouisfed.org/series/'+e['id'],
             '',150,'原始单位、季调、频率及使用条款按采集时元数据核验；FRED 更新时间并非经济数据发布日期。',lambda e=e:fred(e)) for e in CATALOG]

@lru_cache(maxsize=1)
def ny_sofr_rows():
    from collect import fetch, NY
    return json.loads(fetch(NY+'/rates/secured/sofr/search.json?startDate=2018-04-02'))['refRates']

def ny_sofr(field):
    from collect import fetch, NY, number
    rows=ny_sofr_rows()
    valid=[r for r in rows if r.get(field) not in (None,'','N/A','NA','.')]
    return {'points':sorted([dict(date=r['effectiveDate'],value=number(r[field])) for r in valid],key=lambda p:p['date']),
            'missingDates':[r['effectiveDate'] for r in rows if r.get(field) in (None,'','N/A','NA','.')]}

FISCAL_BASE='https://api.fiscaldata.treasury.gov/services/api/fiscal_service/'
def fiscal_rows(path, params):
    from collect import fetch
    rows=[]
    for page in range(1, 101):
        result=json.loads(fetch(FISCAL_BASE+path+'?'+urlencode({**params,'page[size]':10000,'page[number]':page})))
        rows+=result['data']
        if page>=int(result['meta'].get('total-pages',1)): return rows
    raise ValueError('pagination limit exceeded')

def buybacks():
    from collect import number
    rows=fiscal_rows('v1/accounting/od/buybacks_operations',{'filter':'operation_date:gte:2004-01-01','sort':'operation_date'})
    sums={}
    for r in rows:
        if r['total_par_amt_accepted'] not in ('null',None,''):
            d=r['operation_date']; sums[d]=sums.get(d,0)+number(r['total_par_amt_accepted'])/1e9
    return {'points':[dict(date=d,value=v) for d,v in sorted(sums.items())]}

def auctions():
    from collect import number
    rows=fiscal_rows('v1/accounting/od/auctions_query',{'filter':'auction_date:gte:2024-01-01','sort':'-auction_date'})
    updated=fiscal_rows('v1/accounting/od/treasury_securities_auctions_v2',{'filter':'comp_auction_close_date:gte:2024-01-01','sort':'-comp_auction_close_date'})
    for r in updated:
        r['auction_date']=r['comp_auction_close_date']
        r['total_accepted']=r.get('grand_total_par_awarded')
        r['indirect_bidder_accepted']=r.get('indir_bid_comp_par_awarded')
        r['primary_dealer_accepted']=r.get('prim_deal_comp_par_awarded')
        inside=r.get('subtot_comp_inside_awrd'); outside=r.get('subtot_comp_outside_awrd')
        r['comp_accepted']=number(inside)+number(outside) if inside not in ('null',None,'') and outside not in ('null',None,'') else None
    unique={(r['cusip'],r['auction_date']):r for r in rows+updated}
    rows=sorted(unique.values(),key=lambda r:r['auction_date'],reverse=True)
    data=[]
    def val(r,k):
        return None if r.get(k) in (None,'','null') else number(r[k])
    for r in rows:
        data.append({k:r.get(k) for k in ('cusip','security_type','security_term','auction_date','issue_date','maturity_date')} | {
            'offeringAmount':val(r,'offering_amt'),'totalAccepted':val(r,'total_accepted'),
            'bidToCover':val(r,'bid_to_cover_ratio'), 'indirectAccepted':val(r,'indirect_bidder_accepted'),
            'dealerAccepted':val(r,'primary_dealer_accepted'),'competitiveAccepted':val(r,'comp_accepted')})
    from zoneinfo import ZoneInfo
    items=[]
    for r in rows:
        close=r.get('comp_auction_close_time','').replace(' ET','')
        dt=datetime.strptime(r['auction_date']+' '+close,'%Y-%m-%d %I:%M %p').replace(tzinfo=ZoneInfo('America/New_York')) if close else None
        items.append(dict(date=dt.isoformat() if dt else r['auction_date'],title=r['security_type']+' '+r['security_term']+' '+r['cusip'],url='https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/',category='国债拍卖',timeZone='America/New_York',allDay=not bool(dt)))
    completed=[r['auction_date'] for r in data if r['bidToCover'] is not None]
    return dict(items=items,records=data,freshnessDate=max(completed) if completed else None)

def debt_composition():
    from collect import number
    # Summary table avoids counting reopening rows or duplicating CUSIPs.
    rows=fiscal_rows('v1/debt/mspd/mspd_table_1',{'filter':'record_date:gte:2004-01-01','sort':'record_date'})
    by={}
    for r in rows:
        if r['security_type_desc'] not in ('Marketable','Total Marketable'):continue
        cls='Total Marketable' if r['security_type_desc']=='Total Marketable' else r['security_class_desc']; d=r['record_date']
        if cls in ('Bills','Total Marketable'):
            by.setdefault(d,{})[cls]=number(r['total_mil_amt'])
    return {'points':[dict(date=d,value=r['Bills']/r['Total Marketable']*100) for d,r in sorted(by.items()) if r.get('Total Marketable') and 'Bills' in r]}

def acm():
    from collect import fetch,number,NY_NOTICE
    import xlrd
    raw=fetch('https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.csv')
    # The official .csv URL currently returns an OLE Excel workbook.
    book=xlrd.open_workbook(file_contents=raw)
    sheet=book.sheet_by_name('ACM Daily'); col=sheet.row_values(0).index('ACMTP10')
    points=[]
    for i in range(1,sheet.nrows):
        row=sheet.row_values(i)
        d=datetime.strptime(row[0],'%d-%b-%Y').date().isoformat() if isinstance(row[0],str) else xlrd.xldate_as_datetime(row[0],book.datemode).date().isoformat()
        if d>='2004-01-01' and row[col] not in ('',None):points.append(dict(date=d,value=number(row[col])))
    return dict(points=points,attribution=NY_NOTICE+' Adrian, Crump and Moench, Pricing the Term Structure with Linear Regressions (2013). ACM estimates are model estimates, not official forecasts.')

@lru_cache(maxsize=1)
def debt_transactions():
    return fiscal_rows('v1/accounting/dts/public_debt_transactions',{'filter':'record_date:gte:2024-01-01','sort':'record_date'})

def financing(kind):
    from collect import number
    by={}
    for r in debt_transactions():
        if r['security_market']!='Marketable':continue
        # Inflation compensation is a noncash increment, excluded from cash funding.
        if r['security_type'] in ('Inflation-Protected Securities Increment','Federal Financing Bank'):continue
        key=r['transaction_type']; d=r['record_date']
        if r['transaction_today_amt'] in ('null',None,''):continue
        by.setdefault(d,{}).setdefault(key,0)
        by[d][key]+=number(r['transaction_today_amt'])/1000
    return {'points':[dict(date=d,value=(r['Issues']-r['Redemptions'] if kind=='net' else r[kind])) for d,r in sorted(by.items()) if 'Issues' in r and 'Redemptions' in r]}

def taxes(label):
    from collect import number
    rows=fiscal_rows('v1/accounting/mts/mts_table_4',{'filter':'record_date:gte:2004-01-01,classification_desc:eq:'+label,'sort':'record_date'})
    values={r['record_date']:number(r['current_month_net_rcpt_amt'])/1e9 for r in rows if r['current_month_net_rcpt_amt'] not in ('null',None,'')}
    return {'points':[dict(date=d,value=v) for d,v in sorted(values.items())]}

def interest():
    from collect import number
    rows=fiscal_rows('v2/accounting/od/interest_expense',{'filter':'record_date:gte:2004-01-01','sort':'record_date'})
    values={}
    for r in rows:
        # This table contains component rows, not a grand-total row.
        if r['month_expense_amt'] not in ('null',None,''):
            d=r['record_date'];values[d]=values.get(d,0)+number(r['month_expense_amt'])/1e9
    return {'points':[dict(date=d,value=v) for d,v in sorted(values.items())]}

def maturities():
    from collect import fetch,number
    path='v1/debt/mspd/mspd_table_3_market'
    latest=json.loads(fetch(FISCAL_BASE+path+'?sort=-record_date&page[size]=1'))['data'][0]['record_date']
    rows=fiscal_rows(path,{'filter':'record_date:eq:'+latest,'sort':'maturity_date'})
    # Only the first reopening row carries the total outstanding CUSIP balance.
    seen=set(); values={}
    for r in rows:
        cusip=r['security_class2_desc']; amount=r['outstanding_amt'];d=r['maturity_date']
        if amount in ('null',None,'') or d in ('null',None,'') or cusip in seen:continue
        seen.add(cusip);values[d]=values.get(d,0)+number(amount)/1000
    return dict(points=[dict(date=d,value=v) for d,v in sorted(values.items())],asOf=latest,
                freshnessDate=latest)

@lru_cache(maxsize=1)
def tic_rows():
    from collect import fetch,text
    html=fetch('https://ticdata.treasury.gov/Publish/slt_table5.html').decode('utf-8-sig')
    rows=[[text(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',row,re.S)] for row in re.findall(r'<tr[^>]*>(.*?)</tr>',html,re.S)]
    dates=next(r[1:] for r in rows if r and r[0]=='Country')
    if not all(re.fullmatch(r'\d{4}-\d{2}',d) for d in dates):raise ValueError('TIC date headers changed')
    return dates,rows

def tic(country):
    from collect import number
    import calendar
    dates,rows=tic_rows();row=next(r for r in rows if r and r[0]==country)
    points=[]
    for ym,v in zip(dates,row[1:]):
        year,month=map(int,ym.split('-'))
        if v in ('','n.a.','NA'):continue
        points.append(dict(date=ym+f'-{calendar.monthrange(year,month)[1]:02}',value=number(v)))
    return {'points':sorted(points,key=lambda p:p['date'])}

QRA_URL='https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents'
def qra():
    from collect import fetch,text
    from urllib.parse import urljoin
    html=fetch(QRA_URL).decode('utf-8-sig')
    marker=html.find('field--name-field-page-body')
    if marker<0:raise ValueError('QRA content body missing')
    html=html[html.find('>',marker)+1:].split('</article>')[0]
    items=[];future=[];dates=[]
    # Read only explicitly dated document groups. No quarterly-date heuristics.
    blocks=re.split(r'<h3>\s*(?=DOCUMENTS RELEASED)',html,flags=re.I)[1:]
    for block in blocks:
        plain=text(block)
        found=re.search(r'(?:Monday|Tuesday|Wednesday|Thursday|Friday),\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})',plain)
        if not found:continue
        d=datetime.strptime(found[1],'%B %d, %Y').date().isoformat();dates.append(d)
        # Limit links to this dated section, before resource navigation.
        block=block.split('Debt Management Resources')[0]
        from html import unescape
        for quoted,unquoted,title in re.findall(r'<a\b[^>]*href=(?:"([^"]+)"|([^\s>]+))[^>]*>(.*?)</a>',block,re.S):
            title=text(title);url=urljoin('https://home.treasury.gov',unescape(quoted or unquoted))
            if title and url.startswith('https://home.treasury.gov/'):
                items.append(dict(date=d,title=title,url=url,category='Treasury QRA',allDay=True,timeZone='原文未单列时区；仅展示日期'))
        upcoming=re.search(r'next release is scheduled for ([A-Za-z]+\s+\d{1,2}\s*,\s*\d{4})',plain,re.I)
        if upcoming:
            when=datetime.strptime(re.sub(r'\s*,\s*',', ',upcoming[1]),'%B %d, %Y').date().isoformat()
            future.append(dict(date=when,title='Treasury QRA 文件发布（官方下一期安排）',url=QRA_URL,category='Treasury QRA',allDay=True,timeZone='未提供具体时间'))
    if not items:raise ValueError('QRA dated document groups missing')
    return dict(items=items+future,freshnessDate=max(dates))

def bea_calendar():
    from collect import fetch,parse_ics
    return {'items':parse_ics(fetch('https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics'),'BEA','https://www.bea.gov/news/schedule')}

def fomc_calendar():
    from collect import fetch, FED, text
    html=fetch(FED+'/monetarypolicy/fomccalendars.htm').decode()
    items=[]
    from zoneinfo import ZoneInfo
    for block in re.split(r'(?=\d{4} FOMC Meetings)',html)[1:]:
        year=int(block[:4])
        for m in re.finditer(r'fomc-meeting__month[^>]*>(.*?)</div>.*?fomc-meeting__date[^>]*>(.*?)</div>',block,re.S):
            month=text(m[1]); days=text(m[2]).replace('*','')
            # Meeting end date only; do not infer decision release time.
            if '/' in month or not re.fullmatch(r'\d+(?:-\d+)?',days):continue
            dt=datetime.strptime(f'{year} {month} {days.split("-")[-1]}','%Y %B %d').replace(tzinfo=ZoneInfo('America/New_York'))
            items.append(dict(date=dt.isoformat(),title='FOMC 会议结束日（具体发布时间见官方）',url=FED+'/monetarypolicy/fomccalendars.htm',category='FOMC',timeZone='America/New_York',allDay=True))
    return {'items':items}

def extra_sources():
    from collect import NY
    out=[]
    for field,name,unit in [('volumeInBillions','SOFR 成交量','十亿美元'),('percentPercentile1','SOFR 1% 分位','%'),('percentPercentile25','SOFR 25% 分位','%'),('percentPercentile75','SOFR 75% 分位','%'),('percentPercentile99','SOFR 99% 分位','%')]:
        out.append(('ny_'+field,name,'纽约联储',NY+'/rates/secured/sofr/search.json',unit,5,'SOFR 官方成交量 / 利率分位数；按生效日。',lambda f=field:ny_sofr(f)))
    out += [
      ('ACMTP10','ACM 10 年期限溢价','纽约联储','https://www.newyorkfed.org/research/data_indicators/term-premia-tabs','%',5,'ACM 模型估计，日频，不是实际利率或官方预测。',acm),
      ('buybacks','国债回购接受金额','美国财政部', 'https://fiscaldata.treasury.gov/datasets/treasury-securities-buybacks/','十亿美元',45,'同一操作日面值接受金额合计，非市值。',buybacks),
      ('auctions','国债拍卖及分配','美国财政部','https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/','美元',10,'按拍卖日；空字段保持缺失。覆盖 2024 年以来；公布延迟按最新拍卖日提示。',auctions),
      ('bill_share','T-bill 占可交易国债比例','美国财政部','https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/','%',65,'MSPD 月末余额，公众持有加政府内部持有；Bills / Total Marketable。',debt_composition),
      ('calendar_bea','BEA 发布日历','BEA','https://www.bea.gov/news/schedule','',7,'官方 ICS；保留原时区，网页转北京时间。',bea_calendar),
      ('calendar_fomc','FOMC 会议日历','美联储理事会','https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm','',30,'官方会议结束日，无具体发布时间时按全天事件展示。',fomc_calendar),
    ]
    for kind,label in [('Issues','可交易国债发行（现金口径）'),('Redemptions','可交易国债偿还'),('net','可交易国债净融资')]:
        out.append(('funding_'+kind,label,'美国财政部','https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/','十亿美元',5,'DTS 每日可交易债发行 / 偿还；剔除 TIPS 非现金通胀增量及 FFB，不等同拍卖公告规模。2024 年以来。',lambda k=kind:financing(k)))
    for label,name,sid in [('Total -- Individual Income Taxes','个人所得税收入','tax_individual'),('Corporation Income Taxes','企业所得税收入','tax_corporate')]:
        out.append((sid,name,'美国财政部','https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/','十亿美元',75,'MTS 表 4：当月净税收，未季调，原始美元换算十亿美元。',lambda l=label:taxes(l)))
    out.extend([
      ('interest','国债利息支出','美国财政部','https://fiscaldata.treasury.gov/datasets/interest-expense-debt-outstanding/','十亿美元',75,'本项目汇总当月官方费用分项，包含政府内部持有及摊销；不同于联邦预算净利息。',interest),
      ('maturities','国债未来到期面值','美国财政部','https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/','十亿美元',65,'最新月末 MSPD 可交易国债余额按到期日汇总；CUSIP 去重，重开券不重复计数；不是未来净融资预测。',maturities),
      ('qra','QRA 公告与下一期安排','美国财政部',QRA_URL,'',120,'仅提取官方明确日期、标题及原文链接；页面未单列时区时不推断具体发布时间。',qra),
    ])
    for country,name,sid in [('Grand Total','海外美债总持仓','tic_total'),('Japan','日本美债持仓','tic_japan'),('China, Mainland','中国大陆美债持仓','tic_china')]:
        out.append((sid,name,'美国财政部 TIC','https://ticdata.treasury.gov/Publish/slt_table5.html','十亿美元',110,'TIC 表 5 月末持仓，官方滚动 13 个月；按托管所在地归属，不等同最终受益人国籍或资金净流量。',lambda c=country:tic(c)))
    return out
