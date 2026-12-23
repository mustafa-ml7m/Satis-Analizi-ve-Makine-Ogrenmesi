import unittest
from datetime import date

import pandas as pd
from pydantic import ValidationError

from api.schemas import Request
from sales.ingest import clean_days


class Validation(unittest.TestCase):
    def test_schema(self):
        for days in (6,49):
            with self.assertRaises(ValidationError):
                Request(store_id=1,start_date=date(2015,8,1),horizon_days=days,promo_policy="plan")
        with self.assertRaises(ValidationError):
            Request(store_id=1,start_date=date(2015,12,31),horizon_days=7,promo_policy="plan")

    def test_missing_open(self):
        dates = pd.date_range("2015-08-01",periods=48)
        frame = pd.DataFrame(dict(Date=dates,DayOfWeek=dates.dayofweek+1,Id=range(48),
             Store=1,Open=float("nan"),Promo=1,StateHoliday=0,SchoolHoliday=0))
        self.assertTrue(clean_days(frame,True).is_open.eq(1).all())
