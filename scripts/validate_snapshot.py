"""Fail deployment on corrupt caches; emit a compact, reviewable per-series audit."""
import csv
import json
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import ROOT,validate

def audit(path=ROOT/'public/data/snapshot.json', output=ROOT/'docs/SERIES_AUDIT.csv'):
    raw=path.read_text(encoding='utf-8')
    if 'api_key=' in raw.lower() or 'FRED_API_KEY' in raw:raise ValueError('credential marker in public snapshot')
    snapshot=json.loads(raw);seen=set()
    if snapshot['schemaVersion']!=1:raise ValueError('unsupported schema')
    rows=[]
    for d in snapshot['datasets']:
        if d['id'] in seen:raise ValueError('duplicate dataset ID')
        seen.add(d['id'])
        if d['status'] not in ('ok','stale','missing'):raise ValueError('invalid status')
        if d['points'] or d['items']:validate(d)
        meta=d.get('metadata') or {}
        rows.append(dict(id=d['id'],name=d['name'],group=d.get('group','原有功能'),status=d['status'],
          unit=d['unit'],frequency=meta.get('frequency','见口径'),seasonal_adjustment=meta.get('seasonalAdjustment','见口径'),
          latest_observation=max((p['date'] for p in d['points']),default=''),source_updated=meta.get('sourceUpdatedAt',''),
          release_date=meta.get('releaseDate') or '未提供 / 未核验',release_basis=meta.get('releaseBasis',''),release_url=meta.get('releaseSourceUrl',''),last_success=d.get('lastSuccessAt'),
          rights=meta.get('rights','见 docs/SOURCES.md'),source=d['source'],url=d['sourceUrl'],error=d['error'] or ''))
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    print('Snapshot:',len(rows),'datasets;',dict(Counter(r['status'] for r in rows)))
    print('Observations:',sum(len(d['points']) for d in snapshot['datasets']))
    print('Unavailable:',','.join(d['id'] for d in snapshot['datasets'] if d['status']=='missing'))

if __name__=='__main__':audit()
