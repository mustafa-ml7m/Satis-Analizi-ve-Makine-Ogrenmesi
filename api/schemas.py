from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from sales.config import CALENDAR_END, FUTURE

StoreType = Literal["a","b","c","d"]
Granularity = Literal["day","week"]
Scope = Literal["full","partial","none"]


class Row(BaseModel):
    model_config = ConfigDict(extra="allow")


class Health(BaseModel):
    db: str
    api: str
    run_id: int | None
    loaded_run_id: int | None
    model_status: str
    table_counts: dict[str,int]


class Overview(Row):
    total_sales: float
    daily_average: float
    n_stores: int
    n_stores_compared: int
    n_days: int
    excluded_stores: int
    growth: float | None
    promo_difference: float | None
    rmspe: float | None


class Point(Row):
    period: date
    n_stores: int
    total_sales: float
    per_store: float


class Segment(Row):
    label: str
    total_sales: float
    average: float
    n_stores: int


class Store(Row):
    store_id: int
    store_type: str
    assortment: str
    total_sales: float | None = None
    daily_average: float | None = None


class Sale(Row):
    sales_date: date
    sales: int
    promo: int
    is_open: int
    day_of_week: int
    holiday_type: str


class ForecastPoint(Point):
    lower_bound: float
    upper_bound: float


class Forecasts(BaseModel):
    points: list[ForecastPoint]
    coverage_warning: str | None


class StoreSummary(BaseModel):
    store_id: int
    store_type: str
    predicted: float
    n_days: int
    prev_year: float | None
    recent: float | None
    change_rate: float | None


class Week(BaseModel):
    store_type: str
    period: date
    predicted: float


class Summary(Row):
    n_stores: int = 0
    total: float | None = None
    matched_total: float | None = None
    prior_total: float | None = None
    recent_total: float | None = None
    n_stores_compared: int
    n_days: int
    excluded_stores: int
    comparison_period: dict
    store_type_weekly: list[Week]
    store_summaries: list[StoreSummary]


class Model(Row):
    run_id: int
    algorithm: str
    data_source: str
    rmspe: float
    is_active: bool
    mae: float
    rmse: float
    mape: float
    wape: float
    r2: float
    cv_rmspe_mean: float
    cv_rmspe_std: float
    interval_coverage_test: float
    baseline_improvement_pct: float
    target_met: bool


class Backtest(Row):
    period: date
    actual_sales: float
    predicted_sales: float
    residual: float


class Importance(BaseModel):
    feature_name: str
    importance: float
    rank_no: int


class Error(Row):
    label: str
    rmspe: float


class Validation(Row):
    algorithm: str
    fold_no: int
    rmspe: float


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    store_id: int = Field(gt=0,le=65535)
    start_date: date = Field(ge=FUTURE[1])
    horizon_days: int = Field(ge=7,le=48)
    promo_policy: Literal["plan","all_on","all_off"]

    @model_validator(mode="after")
    def dates(self):
        if self.start_date+timedelta(days=self.horizon_days-1)>CALENDAR_END:
            raise ValueError("Bitiş tarihi 31 Aralık 2015'i aşamaz.")
        return self


class Scenario(BaseModel):
    scenario_id: int
    run_id: int
    total_predicted: float
    promo_difference: float
    promo_difference_label: str
    plan_coverage: Scope
    assumptions: list[str]
    days: list[dict]


class ScenarioRecord(Row):
    scenario_id: int
    store_id: int
    total_predicted: float


class Experiment(BaseModel):
    experiment: str
    storage_type: str
    n: int
    mean_ms: float | None
    median_ms: float | None
    std_ms: float | None
    extra: dict
