import unittest
from datetime import date
from decimal import Decimal

from api.schemas import Model, Request, Store, Summary


class NumericContract(unittest.TestCase):
    def test_summary(self):
        # PyMySQL returns SUM and division over exact values as Decimal.
        row = dict(store_id=1, store_type="a", predicted=Decimal("160.5"), n_days=48,
                   prev_year=Decimal("150"), recent=Decimal("100"), change_rate=Decimal(".07"))
        value = Summary(n_stores=1, n_days=48, n_stores_compared=1, excluded_stores=0,
                        comparison_period={}, total=row["predicted"], matched_total=row["predicted"],
                        prior_total=row["prev_year"], recent_total=row["recent"],
                        store_summaries=[row], store_type_weekly=[
                            dict(store_type="a",period="2015-08-03",predicted=row["predicted"])
                        ]).model_dump(mode="json")
        self.assertAlmostEqual(value["matched_total"]/value["prior_total"]-1, .07)
        self.assertGreater(value["store_summaries"][0]["change_rate"], 0)
        self.assertEqual(value["store_type_weekly"][0]["predicted"], 160.5)
        self.assertEqual(value["total"], 160.5)
        self.assertEqual(value["recent_total"], 100)

    def test_model_and_store(self):
        scores = {k: Decimal(".123") for k in (
            "mae","rmse","mape","wape","r2","cv_rmspe_mean","cv_rmspe_std","rmspe",
            "interval_coverage_test","baseline_improvement_pct")}
        model = Model(run_id=1,algorithm="ridge",data_source="relational",is_active=1,
                      target_met=0, **scores).model_dump(mode="json")
        self.assertTrue(all(isinstance(model[key],float) for key in scores))
        shop = Store(store_id=1,store_type="b",assortment="a",daily_average=Decimal("9.5"))
        self.assertEqual(shop.model_dump(mode="json")["daily_average"],9.5)

    def test_last_allowed_day(self):
        item = Request(store_id=1,start_date=date(2015,12,25),horizon_days=7,promo_policy="plan")
        self.assertEqual(item.model_dump(mode="json")["start_date"],"2015-12-25")
