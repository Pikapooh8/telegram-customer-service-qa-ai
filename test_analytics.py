import unittest
from datetime import date
import analytics as a
from sentiment import classify
class AnalyticsTests(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(a.percentile([0,10],.9),9)
        self.assertIsNone(a.latency_stats([1])["median_s"])
        self.assertEqual(a.latency_stats(range(10))["median_s"],4.5)
    def test_sessions(self):
        rows=[{"ts":0,"member":"a"},{"ts":60,"member":"b"},{"ts":3600,"member":"a"}]
        s=a.sessions(rows)
        self.assertEqual(len(s),2); self.assertEqual(s[0]["participants"],2)
    def test_reciprocity(self):
        rows=[{"member":"a","recipient":"b","latency":2},{"member":"b","recipient":"a","latency":5}]
        self.assertEqual(a.interactions(rows)[0]["reciprocity"],1)
    def test_missing_and_zero(self):
        d=a.daily_series([],date(2026,1,1),date(2026,1,14))
        self.assertEqual(len(d),14)
        self.assertIsNone(a.compare_windows(d)["percent_change"])
        self.assertEqual(a.shifts(d),[])
    def test_change(self):
        d=[{"date":str(i),"messages":x} for i,x in enumerate([1,2,1,2,1,2,1,20,21,20,21,20,21,20])]
        self.assertEqual(len(a.shifts(d)),1)
    def test_tones(self):
        self.assertEqual(classify("terima kasih"),"positive")
        self.assertEqual(classify("நன்றி"),"positive")
        self.assertEqual(classify("tak bagus"),"negative")
        self.assertEqual(classify("unfamiliar"),"unknown")
