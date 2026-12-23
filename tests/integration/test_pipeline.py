import os

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from api.main import app
from sales.config import START, TEST
from sales.db import transaction
from sales.loaders import json_loader, relational_loader
from sales.repository import active, one, rows, validate_db

pytestmark = pytest.mark.integration


def test_db(engine):
    with engine.connect() as c:
        validate_db(c)
        assert one(c,"SELECT MIN(sales_date) AS lo,MAX(sales_date) AS hi FROM daily_sales")==dict(lo=START,hi=TEST[2])
        assert not c.scalar(text("""SELECT COUNT(*) FROM daily_sales d LEFT JOIN stores s USING(store_id)
            LEFT JOIN calendar k ON d.sales_date=k.date_key WHERE s.store_id IS NULL OR k.date_key IS NULL"""))
        assert c.scalar(text("SELECT COUNT(DISTINCT store_id,sales_date) FROM daily_sales"))==1017209


@pytest.mark.parametrize("filtered",[True,False])
def test_equal(engine,filtered):
    params = dict(filtered=filtered,sample=int(os.getenv("TEST_SAMPLE_STORES","0")))
    a,_ = relational_loader(engine,**params)
    b,_ = json_loader(engine,**params)
    pd.testing.assert_frame_equal(a,b)


def test_training(engine):
    with engine.connect() as c:
        assert c.scalar(text("SELECT COUNT(*) FROM model_runs WHERE is_active=1"))==1
        m = active(c)
        p = dict(b=m["batch_id"])
        cv = rows(c,"""SELECT algorithm,CAST(params AS CHAR) AS settings,COUNT(*) AS n,
                AVG(rmspe) AS score,STDDEV_POP(rmspe) AS dispersion FROM cv_results
                WHERE batch_id=:b GROUP BY algorithm,settings ORDER BY score,dispersion""",**p)
        assert len(cv)==8 and all(r["n"]==3 for r in cv)
        assert m["algorithm"]==cv[0]["algorithm"]
        assert abs(float(m["cv_rmspe_mean"])-float(cv[0]["score"]))<1e-7
        assert all(m[k] is not None for k in ["target_met","baseline_improvement_pct","interval_coverage_test"])
        assert len(rows(c,"SELECT * FROM model_runs WHERE batch_id=:b",**p))>=4
        assert c.scalar(text("""SELECT COUNT(DISTINCT b.run_id) FROM backtest_predictions b
            JOIN model_runs m USING(run_id) WHERE batch_id=:b"""),p)==3
        assert c.scalar(text("""SELECT COUNT(*) FROM feature_importances f
            JOIN model_runs m USING(run_id) WHERE batch_id=:b"""),p)>0
        assert c.scalar(text("SELECT COUNT(*) FROM v_active_forecasts"))==41088
        assert not c.scalar(text("""SELECT COUNT(*) FROM v_active_forecasts WHERE
             lower_bound>predicted_sales OR upper_bound<predicted_sales OR (is_open=0 AND upper_bound<>0)"""))
        assert c.scalar(text("SELECT COUNT(DISTINCT experiment,storage_type) FROM benchmark_results"))==17


def test_rollback(engine):
    with pytest.raises(RuntimeError):
        with transaction(engine) as c:
            c.execute(text("""INSERT INTO benchmark_results(experiment,storage_type,repetition,extra)
                            VALUES ('rollback_test','json',1,JSON_OBJECT())"""))
            raise RuntimeError()
    with engine.connect() as c:
        assert not c.scalar(text("SELECT COUNT(*) FROM benchmark_results WHERE experiment='rollback_test'"))


def test_live(engine):
    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["loaded_run_id"]==health["run_id"] and health["model_status"]=="ready"
        summary = client.get("/forecasts/summary").json()
        assert summary["n_days"]==48 and summary["n_stores_compared"]>0
        assert all(len(pd.date_range(*period))==48 for period in summary["comparison_period"].values())
        previous = health["table_counts"]["scenario_forecasts"]
        response = client.post("/scenarios",json=dict(store_id=1,start_date="2015-09-15",
                               horizon_days=7,promo_policy="plan"))
        assert response.status_code==200
        assert response.json()["plan_coverage"]=="partial"
        with engine.connect() as c:
            assert c.scalar(text("SELECT COUNT(*) FROM scenario_forecasts"))==previous+1
