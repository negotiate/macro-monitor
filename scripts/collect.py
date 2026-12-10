"""Official-source collectors. Failed requests preserve the last successful payload.

Run from any directory: python scripts/collect.py [--output public/data/snapshot.json]
No credentials, response bodies or arbitrary remote error strings are logged.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
import json
import io
import math
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import zipfile
import sys
from threading import Lock
sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import CATALOG, OFFICIAL_LINKS
from macro import sources as macro_sources, extra_sources, Unavailable

ROOT = Path(__file__).resolve().parents[1]
NY = 'https://markets.newyorkfed.org/api'
FED = 'https://www.federalreserve.gov'
TREASURY = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml'
FISCAL = 'https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance'
IORB_XML = FED + '/releases/prates/data/FRB_PRATES_xml.zip'
NY_NOTICE = ('© 2026 Federal Reserve Bank of New York. Content from the New York Fed subject to the Terms of Use at newyorkfed.org. '
             'The SOFR data is subject to the Terms of Use posted at newyorkfed.org. The New York Fed is not responsible for publication of the SOFR data by Macro Monitor, does not endorse any particular republication, and has no liability for your use. '
             'Macro Monitor is not affiliated with the New York Fed. The New York Fed does not sanction, endorse, or recommend any products or services offered by Macro Monitor. '
             'SOFR Data are calculated using data provided under a license granted to the New York Fed by DTCC Solutions LLC, an affiliate of The Depository Trust & Clearing Corporation. Solutions, its affiliates, and third parties from which they obtained data have no liability for the content of this material. '
             'Amounts displayed in USD billions are converted by Macro Monitor from original USD; daily operation sums are derived by Macro Monitor.')


_host_failures:dict[str,int]={}
_host_lock=Lock()

def fetch(url: str) -> bytes:
    host=urlsplit(url).hostname or ''
    with _host_lock:
        if _host_failures.get(host,0)>=3:raise URLError('source host temporarily unavailable')
    for attempt in range(2):
        try:
            req = Request(url, headers={'User-Agent': os.getenv('COLLECTOR_USER_AGENT', 'macro-monitor/0.1 personal research'), 'Accept': '*/*'})
            with urlopen(req, timeout=15) as response:
                body=response.read(12_000_000)
            with _host_lock:_host_failures.pop(host,None)
            return body
        except HTTPError as e:
            if e.code not in (429,500,502,503,504):raise
            if attempt==1:
                with _host_lock:_host_failures[host]=_host_failures.get(host,0)+1
                raise
        except (URLError, TimeoutError):
            if attempt==1:
                with _host_lock:_host_failures[host]=_host_failures.get(host,0)+1
                raise
        time.sleep(2 ** attempt)
    raise RuntimeError('request failed')


def number(value) -> float:
    n = float(str(value).replace(',', ''))
    if not math.isfinite(n):
        raise ValueError('nonfinite observation')
    return n


def local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def parse_yields(raw: bytes) -> list[dict]:
    points = []
    for entry in ET.fromstring(raw).iter():
        if local(entry.tag) != 'properties':
            continue
        fields = {local(e.tag): e.text for e in entry}
        date = fields.get('NEW_DATE') or fields.get('Date')
        if not date:
            continue
        for tenor in ('2', '5', '10', '30'):
            v = fields.get('BC_' + tenor + 'YEAR') or fields.get('TC_' + tenor + 'YEAR')
            if v is not None:
                points.append({'date': date[:10], 'tenor': tenor + 'Y', 'value': number(v)})
    if not points:
        raise ValueError('no yield observations')
    return sorted(points, key=lambda p: (p['date'], p['tenor']))


def yields(real=False):
    year = datetime.now(timezone.utc).year
    kind = 'daily_treasury_real_yield_curve' if real else 'daily_treasury_yield_curve'
    points = []
    # Previous year guarantees continuity across New Year and holidays.
    for y in (year - 1, year):
        points += parse_yields(fetch(f'{TREASURY}?data={kind}&field_tdr_date_value={y}'))
    return {'points': points[-1600:]}


def sofr():
    data = json.loads(fetch(NY + '/rates/secured/sofr/last/90.json'))['refRates']
    return {'points': [{'date': d['effectiveDate'], 'value': number(d['percentRate'])} for d in data if d['type'] == 'SOFR']}


def parse_iorb(raw: bytes) -> dict[str, float]:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        root = ET.fromstring(archive.read('PRATES_data.xml'))
    rates = {}
    for series in root.iter():
        if local(series.tag) != 'Series' or series.get('SERIES_NAME') != 'RESBM_N.D':
            continue
        if series.get('UNIT') != 'Percent':
            raise ValueError('unexpected IORB unit')
        for obs in series:
            if local(obs.tag) != 'Obs' or obs.get('OBS_STATUS') != 'A':
                continue
            rates[obs.attrib['TIME_PERIOD']] = number(obs.attrib['OBS_VALUE'])
    if not rates:
        raise ValueError('IORB observations missing')
    return rates


def spread_points(sofr_points: list[dict], iorb_rates: dict[str, float]) -> list[dict]:
    # Match by effective date. Rates are percentage points; convert to basis points.
    points = [{'date': p['date'], 'value': round((p['value'] - iorb_rates[p['date']]) * 100, 6)}
              for p in sofr_points if p['date'] in iorb_rates]
    return sorted(points, key=lambda p: p['date'])


def sofr_iorb():
    return {'points': spread_points(sofr()['points'], parse_iorb(fetch(IORB_XML)))}


def parse_operations(raw: bytes, reverse: bool) -> list[dict]:
    records = json.loads(raw)['repo']['operations']
    by_day: dict[str, dict[str, float]] = {}
    for r in records:
        # Exclude term repos, small-value exercises and non-standing operations.
        if r.get('auctionStatus') != 'Results' or r.get('term') != 'Overnight':
            continue
        if r.get('operationType') != ('Reverse Repo' if reverse else 'Repo'):
            continue
        method = r.get('operationMethod')
        if method != ('Fixed Rate' if reverse else 'Full Allotment'):
            continue
        if re.search(r'test|exercise|small.value', r.get('note', ''), re.I):
            continue
        by_day.setdefault(r['operationDate'], {})[r['operationId']] = number(r['totalAmtAccepted']) / 1e9
    return [{'date': d, 'value': sum(ops.values())} for d, ops in sorted(by_day.items())]


def operations(reverse):
    kind = 'reverserepo' if reverse else 'repo'
    return {'points': parse_operations(fetch(f'{NY}/rp/{kind}/all/results/last/200.json'), reverse)}


def parse_tga(raw: bytes) -> list[dict]:
    points = []
    for r in json.loads(raw)['data']:
        if r['account_type'] == 'Treasury General Account (TGA) Closing Balance':
            # FiscalData schema stores today's closing-balance row in open_today_bal.
            # close_today_bal is null in the current published DTS schema.
            points.append({'date': r['record_date'], 'value': number(r['open_today_bal']) / 1000})
    if not points:
        raise ValueError('TGA closing row missing')
    return sorted(points, key=lambda p: p['date'])


def tga():
    return {'points': parse_tga(fetch(FISCAL + '?sort=-record_date&page[size]=500'))}


def text(html):
    return re.sub(r'\s+', ' ', unescape(re.sub('<[^>]+>', ' ', html))).strip()


def parse_h41(raw: bytes) -> list[dict]:
    html = raw.decode('utf-8-sig')
    cells = {cid: text(body) for cid, body in re.findall(r'<t[dh]\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</t[dh]>', html, re.S | re.I)}
    points = []
    # Table 5 consolidated statement: Wednesday total assets. Table 1 continued:
    # Wednesday reserve balances. Select semantic label then validate date header.
    for label, tenor, column in [('Total assets', 'assets', 3), ('Reserve balances with Federal Reserve Banks', 'reserves', 5)]:
        prefix = 't7' if tenor == 'assets' else 't2'
        candidates = [k for k, v in cells.items() if v == label and k.startswith(prefix + 'r')]
        if len(candidates) != 1:
            raise ValueError('ambiguous H41 row')
        row = candidates[0].rsplit('c', 1)[0]
        table = row.split('r')[0]
        header = cells.get(f'{table}h1c{column}', '')
        # Some table headers use a spanning top row. The continued table's
        # Wednesday header remains h1c3 although its data column is c5.
        if tenor == 'reserves':
            header = cells.get(f'{table}h1c3', '')
        match = re.search(r'Wednesday\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})', header)
        if not match:
            raise ValueError('H41 Wednesday header changed')
        date = datetime.strptime(match[1], '%b %d, %Y').date().isoformat()
        points.append({'date': date, 'tenor': tenor, 'value': number(cells[row + 'c' + str(column)]) / 1000})
    return points


def h41():
    return {'points': parse_h41(fetch(FED + '/releases/h41/current/'))}


def parse_rss(raw: bytes, category: str) -> list[dict]:
    items = []
    for node in ET.fromstring(raw).iter():
        if local(node.tag) != 'item':
            continue
        fields = {local(e.tag): e.text or '' for e in node}
        date = fields.get('pubDate') or fields.get('date')
        if not date:
            continue
        try:
            dt = parsedate_to_datetime(date)
        except ValueError:
            dt = datetime.fromisoformat(date.replace('Z', '+00:00'))
        url = fields.get('link', '').replace('http://www.federalreserve.gov/', 'https://www.federalreserve.gov/')
        if not url.startswith('https://www.federalreserve.gov/'):
            continue
        items.append({'date': dt.isoformat(), 'title': fields['title'].strip(), 'url': url, 'category': category})
    if not items:
        raise ValueError('RSS items missing')
    return sorted(items, key=lambda i: i['date'], reverse=True)[:40]


def parse_ics(raw: bytes, category='BLS', base_url='https://www.bls.gov/schedule/') -> list[dict]:
    from zoneinfo import ZoneInfo
    content = re.sub(r'\n[ \t]', '', raw.decode('utf-8-sig').replace('\r', ''))
    items = []
    for event in content.split('BEGIN:VEVENT')[1:]:
        event = event.split('END:VEVENT')[0]
        fields = {}
        for line in event.splitlines():
            if ':' in line:
                k, v = line.split(':', 1)
                fields[k] = v
        key = next((k for k in fields if k.startswith('DTSTART')), None)
        if not key:
            continue
        date = fields[key]
        if len(date) == 8:
            dt = datetime.strptime(date, '%Y%m%d').replace(tzinfo=ZoneInfo('America/New_York'))
        else:
            dt = datetime.strptime(date.rstrip('Z'), '%Y%m%dT%H%M%S')
            tzid=key.split('TZID=')[-1] if 'TZID=' in key else 'America/New_York'
            # BLS VTIMEZONE uses its own US-Eastern identifier.
            tzid={'US-Eastern':'America/New_York'}.get(tzid,tzid)
            zone = timezone.utc if date.endswith('Z') else ZoneInfo(tzid)
            dt = dt.replace(tzinfo=zone)
        title = fields.get('SUMMARY', '').replace('\\,', ',').replace('\\n', ' ')
        if not title:
            continue
        url = fields.get('URL', base_url)
        if not url.startswith('https://'+base_url.split('/')[2]+'/'):
            url = base_url
        items.append({'date': dt.isoformat(), 'title': title, 'url': url, 'category': category, 'timeZone': 'UTC' if date.endswith('Z') else 'America/New_York', 'allDay':len(date)==8})
    if not items:
        raise ValueError('calendar events missing')
    return sorted(items, key=lambda i: i['date'])


def calendar():
    return {'items': parse_ics(fetch('https://www.bls.gov/schedule/news_release/bls.ics'))}


# Registry is the extension point; implement a parser, provenance and rights review
# before adding another source. No generic scraping of unreviewed content.
SOURCES = [
    ('yields', '美国国债收益率', '美国财政部', 'https://home.treasury.gov/treasury-daily-interest-rate-xml-feed', '%', 5, '每日票面收益率曲线；2、5、10、30 年。', lambda: yields()),
    ('real', 'TIPS 实际利率', '美国财政部', 'https://home.treasury.gov/treasury-daily-interest-rate-xml-feed', '%', 5, 'TIPS 实际收益率；不等同于通胀预测。', lambda: yields(True)),
    ('sofr_iorb', 'SOFR − IORB', '纽约联储 SOFR / 美联储理事会 IORB', 'https://www.federalreserve.gov/monetarypolicy/reserve-balances.htm', 'bp', 5, '同一生效日期 SOFR 减 IORB，乘 100 换算基点；缺少任一原始观测则跳过该日期。', sofr_iorb),
    ('rrp', 'ON RRP', '纽约联储', 'https://www.newyorkfed.org/markets/desk-operations/reverse-repo', '十亿美元', 5, '隔夜逆回购接受金额；按操作日期汇总，不是 H.4.1 全部逆回购余额。', lambda: operations(True)),
    ('srf', 'SRF', '纽约联储', 'https://www.newyorkfed.org/markets/desk-operations/repo', '十亿美元', 5, '隔夜 Full Allotment 回购接受金额日内合计；当日数据可能尚不完整，不是未到期余额。', lambda: operations(False)),
    ('tga', 'TGA 财政部账户', '美国财政部 Fiscal Data', 'https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/operating-cash-balance', '十亿美元', 5, 'Daily Treasury Statement：TGA Closing Balance 行，当日收盘余额。', tga),
    ('h41', 'Fed H.4.1', '美联储理事会', FED + '/releases/h41/current/', '十亿美元', 10, '周三时点：总资产与存款机构准备金；非周平均。每周发布，历史由成功采集逐步累积。', h41),
    ('fomc', 'FOMC / 货币政策公告', '美联储理事会', FED + '/feeds/press_monetary.xml', '', 60, '官方货币政策 RSS，包括 FOMC 决议、纪要及其他政策公告；仅标题和原文链接。', lambda: {'items': parse_rss(fetch(FED + '/feeds/press_monetary.xml'), '货币政策')}),
    ('h41rss', 'H.4.1 发布公告', '美联储理事会', FED + '/feeds/h41.xml', '', 10, '官方 H.4.1 RSS；仅标题、日期及原文链接。', lambda: {'items': parse_rss(fetch(FED + '/feeds/h41.xml'), 'H.4.1')}),
    ('calendar', '经济日历', '美国劳工统计局 BLS', 'https://www.bls.gov/schedule/', '', 7, 'BLS 官方 ICS 发布日程；时间在界面转为北京时间。未覆盖 BEA、QRA 与公司财报；计划可能调整。', calendar),
]


from additional import sources as calendar_nowcast_sources
SOURCES += macro_sources() + extra_sources() + calendar_nowcast_sources()


def validate(payload):
    if not payload.get('points') and not payload.get('items'):
        raise ValueError('empty source payload')
    for p in payload.get('points', []):
        number(p['value'])
        datetime.fromisoformat(p['date'])
    for item in payload.get('items', []):
        datetime.fromisoformat(item['date'])
        if not item['title'] or not item['url'].startswith('https://'):
            raise ValueError('invalid item')


def collect_one(source, previous, now):
    sid, name, publisher, url, unit, max_age, note, loader = source
    result = dict(id=sid, name=name, source=publisher, sourceUrl=url, unit=unit, maxAgeDays=max_age, note=note,
                  attemptedAt=now, lastSuccessAt=previous.get('lastSuccessAt'), points=previous.get('points', []),
                  items=previous.get('items', []), error=None, status='missing')
    for key in ('metadata','records','missingDates','freshnessDate','asOf','attribution'):
        if key in previous: result[key]=previous[key]
    if previous.get('metadata'): result.update(unit=previous.get('unit',unit), source=previous.get('source',publisher),maxAgeDays=previous.get('maxAgeDays',max_age))
    entry=next((e for e in CATALOG if e['id']==sid),None)
    if entry: result.update(group=entry['group'],kind=entry['kind'])
    elif sid.startswith('ny_'): result['group']='美国流动性'
    elif sid in ('buybacks','auctions','bill_share','interest','maturities','qra') or sid.startswith(('funding_','tax_','tic_')): result['group']='财政与美债'
    elif sid=='ACMTP10': result['group']='金融风险'
    elif sid.startswith('nowcast_'): result['group']='通胀';result['kind']='forecast'
    if sid in ('sofr', 'sofr_iorb', 'rrp', 'srf') or sid.startswith('ny_'):
        result['attribution'] = NY_NOTICE.replace('© 2026', '© ' + now[:4])
        if sid == 'sofr_iorb':
            result['attribution'] += ' SOFR − IORB is calculated by Macro Monitor using Federal Reserve Board IORB data.'
    try:
        payload = loader()
        if payload.get('unavailableReason'):
            meta=payload.get('metadata') or {}
            result.update(metadata=meta,unit=meta.get('originalUnit',unit),source=meta.get('publisher',publisher)+' via FRED' if entry and meta.get('publisher') else publisher,error=payload['unavailableReason'],points=[],items=[],status='missing')
            return result
        validate(payload)
        if payload.get('metadata') and entry:
            freq=payload['metadata']['frequency'].lower()
            result['maxAgeDays']= 200 if 'quarter' in freq else 75 if 'month' in freq else 16 if 'week' in freq else 5
        if sid == 'h41' or sid.startswith('tic_'):
            merged = {(p['date'], p.get('tenor')): p for p in result['points'] + payload['points']}
            payload['points'] = sorted(merged.values(), key=lambda p: (p['date'], p.get('tenor', '')))[-1040:]
        result.update(payload, status='ok', lastSuccessAt=now)
    except Exception as e:
        result['status'] = 'stale' if result['points'] or result['items'] else 'missing'
        result['error'] = str(e) if isinstance(e,Unavailable) else 'HTTP ' + str(e.code) if isinstance(e, HTTPError) else ('解析或格式校验失败' if isinstance(e, (ValueError, KeyError, ET.ParseError)) else '网络连接或源站不可用')
    return result


def match_release_dates(datasets):
    """Only associate a published schedule when its date equals source update.

    The calendar is evidence of the official *scheduled* date, not proof that
    a release occurred at that instant. Do not infer dates for other series.
    """
    by={d['id']:d for d in datasets}
    groups=[('calendar','Consumer Price Index',{'CPIAUCSL','CPIAUCNS','CPILFESL','CPILFENS','CUSR0000SAH1','CPIENGSL'}),
            ('calendar','Producer Price Index',{'PPIFIS','PPIFES'}),
            ('calendar','Employment Situation',{'PAYEMS','USPRIV','USGOVT','UNRATE','U6RATE','CIVPART','EMRATIO','LNS11300060','LNS12300060','CES0500000003','AWHAETP','TEMPHELPS','LNS12500000','LNS12600000','USMINE','USCONS','MANEMP','USTPU','USINFO','USFIRE','USPBS','USEHS','USLAH','USSERV'}),
            ('calendar','Job Openings and Labor Turnover Survey',{'JTSJOL','JTSHIL','JTSQUL','JTSLDL'}),
            ('calendar_bea','Personal Income and Outlays',{'PCEPI','PCEPILFE','PCEC96','DSPIC96','PSAVERT'}),
            ('calendar_bea','GDP',{'GDP','GDPC1','CP'})]
    for calendar_id,title,ids in groups:
        events=by.get(calendar_id,{}).get('items',[])
        for sid in ids:
            d=by.get(sid,{});meta=d.get('metadata')
            if not meta:continue
            try: updated=datetime.strptime(meta.get('sourceUpdatedAt',''),'%b %d, %Y').date().isoformat()
            except ValueError:continue
            event=next((i for i in events if i['title'].startswith(title) and i['date'][:10]==updated),None)
            if event:meta.update(releaseDate=updated,releaseBasis='官方日历计划日期与 FRED 源更新时间一致；实际发布仍以原始报告为准',releaseSourceUrl=event['url'])


def run(output: Path):
    old = {}
    if output.exists():
        # Invalid local JSON is a hard failure; never silently destroy a cache.
        old = {d['id']: d for d in json.loads(output.read_text(encoding='utf-8'))['datasets']}
    if output.resolve()==(ROOT/'public/data/snapshot.json').resolve():
        from seed_cache import supplement
        old=supplement(old,ROOT/'scripts/seed')
    with _host_lock:_host_failures.clear()
    now = datetime.now(timezone.utc).isoformat()
    def collect_and_report(s):
        d=collect_one(s,old.get(s[0],{}),now)
        print(d['id'],d['status'],len(d['points']),len(d['items']),d['error'] or '',flush=True)
        return d
    with ThreadPoolExecutor(max_workers=4) as pool:
        datasets = list(pool.map(collect_and_report, SOURCES))
    by={d['id']:d for d in datasets}
    for sid,legs in [('yields',[('DGS2','2Y'),('DGS5','5Y'),('DGS10','10Y'),('DGS30','30Y')]),('real',[('DFII10','10Y')])]:
        if sid not in by:continue
        target=by[sid]
        history=[dict(p,tenor=tenor) for parent,tenor in legs for p in by.get(parent,{}).get('points',[])]
        # Fresh direct Treasury observations win on overlap, FRED backfills history.
        merged={(p['date'],p.get('tenor')):p for p in old.get(sid,{}).get('points',[])+history+target['points']}
        target['points']=sorted(merged.values(),key=lambda p:(p['date'],p.get('tenor','')))
        target['note']+=' 历史以美国财政部数据 via FRED 补齐至 2004 年（按可用性）。'
    match_release_dates(datasets)
    from transforms import derived
    datasets += derived(datasets,now)
    snapshot = {'schemaVersion': 1, 'generatedAt': now, 'datasets': datasets, 'officialLinks':OFFICIAL_LINKS,
                'vintage':{'capturedAt':now,'method':'latest snapshot; immutable vintages deferred to phase 3'}}
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix('.tmp')
    tmp.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(',',':'), allow_nan=False) + '\n', encoding='utf-8')
    tmp.replace(output)
    print('Derived datasets:', len(datasets)-len(SOURCES),flush=True)
    return 0 if any(d['status'] == 'ok' for d in datasets) else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'public/data/snapshot.json')
    raise SystemExit(run(parser.parse_args().output))
