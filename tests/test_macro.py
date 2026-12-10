import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import unittest
from unittest.mock import patch
import json
import macro
import collect
from transforms import lagged, align_subtract, derived

class MacroTests(unittest.TestCase):
    def test_calendar_lags_do_not_cross_missing_months(self):
        p=[dict(date='2026-01-01',value=100),dict(date='2026-03-01',value=103)]
        self.assertEqual(lagged(p),[])
        self.assertEqual(lagged(p,2),[dict(date='2026-03-01',value=3)])

    def test_compounded_annualization(self):
        p=[dict(date='2026-01-01',value=100),dict(date='2026-04-01',value=101)]
        self.assertAlmostEqual(lagged(p,3,True,True)[0]['value'],(1.01**4-1)*100)

    def test_csv_missing_and_zero(self):
        r=macro.parse_fred_csv(b'observation_date,X\n2026-01-01,0\n2026-02-01,.\n2026-03-01,2','X')
        self.assertEqual(r['points'][0]['value'],0)
        self.assertEqual(r['missingDates'],['2026-02-01'])

    def test_alignment_never_uses_future_or_old_values(self):
        a=[dict(date='2026-12-09',value=100)]
        b=[dict(date='2026-12-10',value=10)]
        c=[dict(date='2026-12-09',value=5)]
        self.assertEqual(align_subtract(a,b,c),[])
        self.assertEqual(align_subtract(a,[dict(date='2026-12-01',value=10)],c),[])
        self.assertEqual(align_subtract(a,[dict(date='2026-12-08',value=10)],c)[0]['value'],85)

    def test_derived_inherits_stale_and_exact_three_month_average(self):
        d=dict(id='PAYEMS',kind='employment',group='就业',name='非农',unit='千人',status='stale',source='BLS via FRED',sourceUrl='https://fred.stlouisfed.org/',maxAgeDays=75,lastSuccessAt='2026-12-01',points=[dict(date='2026-01-01',value=100),dict(date='2026-02-01',value=110),dict(date='2026-04-01',value=120)])
        r=derived([d],'2026-12-10')
        self.assertEqual(next(x for x in r if x['id']=='PAYEMS_change')['status'],'stale')
        self.assertEqual(next(x for x in r if x['id']=='PAYEMS_ma3')['points'],[])

    def test_permission_failure_does_not_publish_values(self):
        source=('restricted','n','s','https://fred.stlouisfed.org/','',5,'',lambda:dict(points=[],metadata={'rights':'Pre-approval required'},unavailableReason='需许可'))
        r=collect.collect_one(source,dict(points=[dict(date='2026-12-01',value=1)]),'2026-12-10')
        self.assertEqual(r['points'],[])
        self.assertEqual(r['error'],'需许可')

    def test_bea_ics_utc_and_dst(self):
        raw=b'BEGIN:VCALENDAR\r\r\nBEGIN:VEVENT\r\r\nDTSTART:20260710T123000Z\r\r\nSUMMARY:Income\r\r\nEND:VEVENT\r\r\nEND:VCALENDAR'
        p=collect.parse_ics(raw,'BEA','https://www.bea.gov/news/schedule')[0]
        self.assertEqual(p['timeZone'],'UTC')
        self.assertEqual(p['category'],'BEA')

    def test_bls_custom_timezone_alias(self):
        raw=b'BEGIN:VEVENT\nDTSTART;TZID=US-Eastern:20260710T083000\nSUMMARY:Jobs\nEND:VEVENT'
        self.assertEqual(collect.parse_ics(raw)[0]['date'],'2026-07-10T08:30:00-04:00')

    def test_qra_excludes_navigation_and_handles_unquoted_links(self):
        raw=b'<meta content="DOCUMENTS RELEASED fake"><article><div class="field--name-field-page-body"><h3>DOCUMENTS RELEASED at 8:30 AM Wednesday, November 4, 2026</h3><a href=/news/press-releases/x>Policy Statement</a><p>(The next release is scheduled for February 3<strong>,</strong> 2027)</p></div></article><a href="/navigation">Other</a>'
        with patch.object(collect,'fetch',return_value=raw):result=macro.qra()
        self.assertEqual(len(result['items']),2)
        self.assertEqual(result['items'][0]['title'],'Policy Statement')
        self.assertEqual(result['items'][1]['date'],'2027-02-03')

    def test_own_series_rights_and_identity(self):
        raw=b'<meta name="citation_short_title" content="X"><meta name="series-tag" content="copyrighted: pre-approval required"><title>X</title><div id="series-meta-row">Not Seasonally Adjusted<span class="series-meta-value-units">Percent</span><span class="series-meta-value-frequency">Monthly</span><span class="series-meta-updated-date">Dec 1, 2026</span>Source:<a>Owner</a></div><p>Related: Public Domain: Citation Requested</p>'
        self.assertFalse(macro.parse_fred_metadata(raw,'X')['public'])
        with self.assertRaises(ValueError):macro.parse_fred_metadata(raw,'Y')

    def test_release_calendar_requires_matching_family_and_update_date(self):
        cpi=dict(id='CPIAUCSL',metadata={'sourceUpdatedAt':'Nov 10, 2026'})
        ppi=dict(id='PPIFIS',metadata={'sourceUpdatedAt':'Nov 10, 2026'})
        calendar=dict(id='calendar',items=[dict(title='Consumer Price Index',date='2026-11-10T08:30:00-05:00',url='https://www.bls.gov/schedule/')])
        collect.match_release_dates([cpi,ppi,calendar])
        self.assertEqual(cpi['metadata']['releaseDate'],'2026-11-10')
        self.assertIn('计划',cpi['metadata']['releaseBasis'])
        self.assertNotIn('releaseDate',ppi['metadata'])

    def test_fiscal_pagination_is_not_silently_truncated(self):
        responses=[dict(data=[{'v':1}],meta={'total-pages':2}),dict(data=[{'v':2}],meta={'total-pages':2})]
        with patch.object(collect,'fetch',side_effect=[json.dumps(r).encode() for r in responses]) as f:
            self.assertEqual(macro.fiscal_rows('test',{}),[{'v':1},{'v':2}])
            self.assertIn('number%5D=2',f.call_args.args[0])

if __name__=='__main__':unittest.main()
