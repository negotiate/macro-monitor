import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location('collect', Path(__file__).resolve().parents[1] / 'scripts/collect.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

class CollectTests(unittest.TestCase):
    def test_iorb_official_series_and_same_date_spread(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, 'w') as z:
            z.writestr('PRATES_data.xml', '<root><Series SERIES_NAME="RESBME_N.D" UNIT="Percent"><Obs OBS_STATUS="A" TIME_PERIOD="2026-12-01" OBS_VALUE="9"/></Series><Series SERIES_NAME="RESBM_N.D" UNIT="Percent"><Obs OBS_STATUS="A" TIME_PERIOD="2026-12-01" OBS_VALUE="4.15"/><Obs OBS_STATUS="A" TIME_PERIOD="2026-12-02" OBS_VALUE="4.15"/></Series></root>')
        rates = c.parse_iorb(raw.getvalue())
        self.assertEqual(c.spread_points([{'date':'2026-12-02','value':4.10},{'date':'2026-12-01','value':4.25},{'date':'2026-12-03','value':4.20}], rates), [{'date':'2026-12-01','value':10.0},{'date':'2026-12-02','value':-5.0}])

    def test_yields_namespaces_nulls_and_real_rates(self):
        xml = b'<feed xmlns:m="urn:m" xmlns:d="urn:d"><m:properties><d:NEW_DATE>2026-12-01T00:00:00</d:NEW_DATE><d:BC_2YEAR>0</d:BC_2YEAR><d:BC_10YEAR m:null="true"/><d:TC_5YEAR>1.75</d:TC_5YEAR></m:properties></feed>'
        self.assertEqual(c.parse_yields(xml), [{'date':'2026-12-01','tenor':'2Y','value':0}, {'date':'2026-12-01','tenor':'5Y','value':1.75}])

    def test_tga_closing_row_and_unit_conversion(self):
        rows = [{'account_type':'Treasury General Account (TGA) Opening Balance','record_date':'2026-12-01','open_today_bal':'900000'}, {'account_type':'Treasury General Account (TGA) Closing Balance','record_date':'2026-12-01','open_today_bal':'860601','close_today_bal':'null'}]
        self.assertEqual(c.parse_tga(json.dumps({'data':rows}).encode())[0]['value'], 860.601)

    def test_repo_filters_deduplicates_and_sums_intraday(self):
        row = dict(operationId='a',operationDate='2026-12-01',operationType='Repo',auctionStatus='Results',operationMethod='Full Allotment',term='Overnight',totalAmtAccepted=1e9)
        rows = [row,row,{**row,'operationId':'b','totalAmtAccepted':2e9},{**row,'operationId':'term','term':'7-Day'},{**row,'operationId':'test','note':'Small value exercise'},{**row,'operationId':'variable','operationMethod':'Multiple Price'},{**row,'operationId':'not-results','auctionStatus':'Pending'}]
        self.assertEqual(c.parse_operations(json.dumps({'repo':{'operations':rows}}).encode(),False),[{'date':'2026-12-01','value':3}])

    def test_failure_keeps_success_timestamp_and_history(self):
        prior = dict(lastSuccessAt='2026-12-01T00:00:00Z',points=[{'date':'2026-12-01','value':8}],items=[])
        def fail(): raise ValueError('bad response with sensitive information')
        source = ('test','name','source','https://example.com','%',5,'note',fail)
        result = c.collect_one(source,prior,'2026-12-10T00:00:00Z')
        self.assertEqual(result['status'],'stale')
        self.assertEqual(result['points'],prior['points'])
        self.assertEqual(result['lastSuccessAt'],prior['lastSuccessAt'])
        self.assertNotIn('sensitive',result['error'])
        self.assertEqual(c.collect_one(source,{},'2026-12-10')['status'],'missing')

    def test_empty_or_invalid_data_does_not_replace_cache(self):
        for payload in ({'points':[]},{'points':[{'date':'2026-12-01','value':float('nan')}]}):
            source = ('x','n','s','https://example.com','%',5,'',lambda:payload)
            self.assertEqual(c.collect_one(source,{},'2026-12-10')['status'],'missing')

    def test_rdf_rss_http_upgraded(self):
        xml = b'<rdf:RDF xmlns:rdf="urn:rdf" xmlns="http://purl.org/rss/1.0/" xmlns:dc="urn:dc"><item><title>H41 update</title><link>http://www.federalreserve.gov/feeds/H41.html#1</link><dc:date>2026-12-01T17:00:00-05:00</dc:date><description>Not copied</description></item></rdf:RDF>'
        item = c.parse_rss(xml,'H41')[0]
        self.assertTrue(item['url'].startswith('https://'))
        self.assertNotIn('description',item)

    def test_h41_requires_known_row_and_wednesday_header(self):
        html = b'<table><td id="t7r25c1">Total assets</td><td id="t7h1c3">Wednesday<br>Dec 2, 2026</td><td id="t7r25c3">6,737,773</td><td id="t9r1c1">Total assets</td><td id="t2r16c1">Reserve balances with Federal Reserve Banks</td><td id="t2h1c3">Wednesday<br>Dec 2, 2026</td><td id="t2r16c5">2,911,233</td></table>'
        self.assertEqual(c.parse_h41(html)[0],{'date':'2026-12-02','tenor':'assets','value':6737.773})
        with self.assertRaises(ValueError): c.parse_h41(html.replace(b'Wednesday',b'Thursday'))

    def test_ics_unfolding_and_timezone(self):
        xml = b'BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART;TZID=America/New_York:20261210T083000\r\nSUMMARY:Consumer Price\r\n Index\r\nEND:VEVENT\r\nEND:VCALENDAR'
        item = c.parse_ics(xml)[0]
        self.assertEqual(item['date'],'2026-12-10T08:30:00-05:00')
        self.assertEqual(item['title'],'Consumer PriceIndex')

    def test_atomic_output_and_all_failure_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)/'snapshot.json'
            with patch.object(c, 'SOURCES', [('x','n','s','https://example.com','%',5,'',lambda: {'points':[]})]):
                self.assertEqual(c.run(output),1)
            self.assertEqual(json.loads(output.read_text(encoding='utf-8'))['datasets'][0]['status'],'missing')
            self.assertFalse(output.with_suffix('.tmp').exists())

if __name__ == '__main__': unittest.main()
