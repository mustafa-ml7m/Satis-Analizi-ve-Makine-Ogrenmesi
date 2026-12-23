import unittest
from datetime import date, timedelta

import numpy as np
import pandas as pd

from sales.baseline import SeasonalNaive
from sales.config import CV, FUTURE, TEST, WINDOWS
from sales.features import HISTORY, build_history_features, engineering
from sales.ingest import calendar, first_day, holiday, monday
from sales.metrics import coverage, interval, metrics, quantiles
from sales.selection import CANDIDATES, select


def fixture():
    d = pd.DataFrame(list(calendar())[:70]).rename(columns={"date_key":"sales_date"})
    d.sales_date = pd.to_datetime(d.sales_date)
    return d.assign(store_id=1,sales=np.arange(70)+100,promo=np.arange(70)%2,
                    store_type="a",is_open=1)


class Unit(unittest.TestCase):
    def test_metrics(self):
        m = metrics([0,10,20],[100,5,25])
        self.assertAlmostEqual(m["rmspe"],np.sqrt(.15625))
        self.assertAlmostEqual(m["mape"],.375)
        self.assertAlmostEqual(m["wape"],1/3)
        self.assertAlmostEqual(m["mae"],5)

    def test_calendar(self):
        self.assertEqual(len(list(calendar())),1095)
        self.assertEqual(holiday("0"),holiday(0))
        self.assertEqual(first_day(2013,3),date(2013,3,1))
        self.assertEqual(monday(2015,1),date(2014,12,29))
        self.assertIsNone(monday(np.nan,13))
        d = fixture().assign(month=9,competition_open_date=pd.Timestamp("2016-01-01"),
                             has_promo2=0,promo2_start_date=pd.NaT,promo_interval="Mar,Jun,Sept,Dec")
        self.assertTrue(engineering(d).is_promo2_month.eq(1).all())
        self.assertTrue(engineering(d).competition_open_months.eq(0).all())

    def test_history(self):
        d = fixture()
        end = d.sales_date[49]
        a = build_history_features(d,end,d)
        self.assertTrue(a.iloc[:28][HISTORY].isna().all().all())
        self.assertAlmostEqual(a.store_mean_log_sales[28],np.log1p(d.sales[:28]).mean())
        change = d.copy()
        change.loc[32:,"sales"] *= 9
        b = build_history_features(change,end,change)
        pd.testing.assert_frame_equal(a.loc[:32,HISTORY],b.loc[:32,HISTORY])
        self.assertTrue(a.store_history_days[50:].eq(50).all())
        self.assertAlmostEqual(a.store_mean_log_sales[69],np.log1p(d.sales[:50]).mean())
        self.assertEqual(a.store_dow_mean_log_sales[53],a.store_dow_mean_log_sales[60])

    def test_windows(self):
        self.assertEqual(len(CV),3)
        self.assertEqual(TEST,(date(2015,6,13),date(2015,6,14),date(2015,7,31)))
        self.assertEqual(FUTURE,(TEST[2],date(2015,8,1),date(2015,9,17)))
        dates = set()
        for cutoff,start,end in WINDOWS:
            self.assertEqual(cutoff+timedelta(days=1),start)
            block = set(pd.date_range(start,end))
            self.assertEqual(len(block),48)
            self.assertFalse(dates & block)
            dates |= block

    def test_selection(self):
        scores = {i:[1,2,3] for i in range(len(CANDIDATES))}
        scores[2] = [2]*3
        self.assertEqual(select(scores)[1],2)
        scores[6] = [1,1,1]
        self.assertEqual(select(scores)[1],6)

    def test_naive(self):
        d = fixture()
        d.promo = 0
        d.loc[0,"promo"] = 1
        model = SeasonalNaive().fit(d,d.sales_date.max())
        x = d.iloc[:5].copy()
        x["store_id"] = [1,1,1,2,3]
        x["promo"] = [0,1,1,0,0]
        x["day_of_week"] = [2,2,8,2,2]
        x.loc[4,"store_type"] = "b"
        pred,levels = model.predict_levels(x)
        self.assertTrue(np.isfinite(pred).all())
        self.assertEqual(levels.tolist(),[1,2,3,4,5])

    def test_intervals(self):
        q = quantiles([[0.,-1.],[1.]])
        np.testing.assert_allclose(q,[-.8,.8])
        lo,p,hi = interval(np.array([0,2]),q)
        self.assertTrue(((lo<=p)&(p<=hi)).all())
        self.assertEqual(coverage(np.array([0,10]),np.array([0,1]),np.array([1,9])),.5)
