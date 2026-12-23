from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from api.deps import Registry, connection
from api.main import app

REQUEST = dict(store_id=1,start_date="2015-08-01",horizon_days=7,promo_policy="plan")


@pytest.fixture
def client():
    conn = MagicMock()
    conn.scalar.return_value = 0
    conn.execute.return_value.mappings.return_value = []
    app.dependency_overrides[connection] = lambda:conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_gets(client):
    with patch("api.deps.active",return_value=None),patch("api.routers.models.active",return_value=None), \
         patch("api.routers.stats.one",return_value=dict(total_sales=1,daily_average=1,n_stores=1,
             rmspe=None,promo_difference=None,n_stores_compared=1,n_days=212,excluded_stores=0,growth=None)), \
         patch("api.routers.stores.rows",return_value=[dict(store_id=1,store_type="a",assortment="b",
             sales_date="2015-01-01",sales=5,promo=0,is_open=1,day_of_week=4,holiday_type="0")]), \
         patch("api.routers.forecasts.one",return_value=dict(n_days=48,n_stores_compared=1,excluded_stores=0)):
        for path in ["/health","/stats/overview","/stats/timeseries","/stats/breakdown?dimension=promo",
            "/stores","/stores/1","/stores/1/history","/forecasts","/forecasts/summary","/models",
            "/models/active","/models/1/backtest","/models/1/feature-importances",
            "/models/1/error-breakdown","/models/cv-results","/scenarios","/benchmarks/summary"]:
            response = client.get(path)
            assert response.status_code==200,(path,response.text)


def test_scenarios(client):
    with patch("api.routers.scenarios.registry.refresh",return_value=(None,None,None,"empty")):
        assert client.post("/scenarios",json=REQUEST).status_code==503
        assert client.post("/scenarios",json=REQUEST|{"horizon_days":6}).status_code==422
    with patch("api.routers.scenarios.registry.refresh",return_value=(1,1,{},"ready")), \
         patch("api.routers.scenarios.scenario") as write:
        write.return_value = dict(scenario_id=1,run_id=1,total_predicted=8,promo_difference=0,
            promo_difference_label="model tahmini",plan_coverage="full",assumptions=[],days=[])
        assert client.post("/scenarios",json=REQUEST).status_code==200
        write.assert_called_once()
        write.side_effect = LookupError("mağaza yok")
        assert client.post("/scenarios",json=REQUEST|{"store_id":8000}).status_code==404


def test_refresh():
    reg = Registry()
    with patch("api.deps.active",side_effect=[{"run_id":r} for r in [1,2,3]]), \
         patch("api.deps.load_bundle",side_effect=["a","b",OSError()]):
        assert reg.refresh(None)[1]==1
        assert reg.refresh(None)[1]==2
        assert reg.refresh(None)==(3,2,"b","stale")
