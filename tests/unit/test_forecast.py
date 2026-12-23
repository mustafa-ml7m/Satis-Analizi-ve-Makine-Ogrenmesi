import json
import unittest

import pandas as pd

from sales.baseline import SeasonalNaive
from sales.features import freeze, past
from sales.forecast import simulate
from tests.unit.test_core import fixture


class ForecastTest(unittest.TestCase):
    def test_plan(self):
        d = fixture()
        end = d.sales_date[59]
        bundle = dict(model=SeasonalNaive().fit(d,end),stats=freeze(past(d,end)),q=(-.2,.3))
        frame = d.iloc[60:].assign(competition_open_date=pd.NaT,promo2_start_date=pd.NaT,
                                   has_promo2=0,promo_interval=None)
        frame.loc[60,"is_open"] = 0
        for policy in ("plan","all_on","all_off"):
            for n,scope in [(0,"none"),(5,"partial"),(10,"full")]:
                result = simulate(bundle,frame.assign(planned=frame.index<60+n),policy)
                json.dumps(result,allow_nan=False)
                self.assertEqual(result["plan_coverage"],scope)
                self.assertEqual(bool(result["assumptions"]),scope!="full")
                self.assertEqual(result["days"][0]["upper_bound"],0)
                self.assertGreater(result["days"][1]["predicted_sales"],0)
                self.assertEqual(len(result["days"]),10)
