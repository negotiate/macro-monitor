"""Restore verified observations when the hosted runner cannot reach FRED.

The dated metadata was audited on the local machine; seed observation dates
and values are retained verbatim. A seed is never a successful current fetch.
"""
import csv
import json
import math
from datetime import date
from pathlib import Path

ALLOWED={'Public Domain: Citation Requested','Copyrighted: Citation Required'}

def supplement(previous,directory:Path):
    metadata=directory/'metadata.csv'
    if not metadata.exists():return previous
    with metadata.open(encoding='utf-8-sig',newline='') as f:
        rows={row['id']:row for row in csv.DictReader(f)}
    for path in sorted(directory.glob('points-*.json')):
        for sid,obs in json.loads(path.read_text(encoding='utf-8')).items():
            row=rows[sid];rights=row['rights']
            if rights not in ALLOWED or row['status']!='ok':continue
            old=previous.get(sid,{})
            old_rights=(old.get('metadata') or {}).get('rights')
            if old_rights and old_rights not in ALLOWED:continue
            if old.get('points') or old.get('items'):continue
            points=[]
            for day,value in obs:
                day=str(day);when=date.fromisoformat(f'{day[:4]}-{day[4:6]}-{day[6:]}').isoformat()
                if not math.isfinite(float(value)):raise ValueError('invalid seed observation')
                points.append(dict(date=when,value=float(value)))
            if not points:continue
            freq=row['frequency'].lower();age=200 if 'quarter' in freq else 75 if 'month' in freq else 16 if 'week' in freq else 5
            publisher=row['source'].removesuffix(' via FRED')
            meta=dict(seriesId=sid,originalUnit=row['unit'],frequency=row['frequency'],seasonalAdjustment=row['seasonal_adjustment'],
                      sourceUpdatedAt=row['source_updated'],releaseDate=row['release_date'] if row['release_date']!='未提供 / 未核验' else None,
                      rights=rights,rightsUrl=row['url'],publisher=publisher,title=row['name'],verifiedAt=row['last_success'],access='本地核验成功快照 · 初始备用历史')
            if row.get('release_basis'):meta.update(releaseBasis=row['release_basis'],releaseSourceUrl=row['release_url'])
            previous[sid]=dict(id=sid,name=row['name'],source=row['source'],sourceUrl=row['url'],unit=row['unit'],
                               lastSuccessAt=row['last_success'],status='stale',maxAgeDays=age,metadata=meta,
                               points=sorted(points,key=lambda p:p['date']),items=[],
                               attribution=f'{publisher}, series [{sid}], retrieved from FRED, Federal Reserve Bank of St. Louis; {row["url"]}. Local verified cache.')
    return previous
