from datetime import date
from pathlib import Path
from time import perf_counter

import pandas as pd

from .config import CALENDAR_END, FUTURE, START, TEST

INTERVALS = ["Jan,Apr,Jul,Oct", "Feb,May,Aug,Nov", "Mar,Jun,Sept,Dec"]
HOLIDAYS = {"0":1, "a":2, "b":3, "c":4}


def holiday(value):
    return HOLIDAYS[str(value).removesuffix(".0").strip()]


def first_day(year, month):
    if pd.isna(year) or pd.isna(month):
        return None
    return date(int(year), int(month), 1)


def monday(year, week):
    if pd.isna(year) or pd.isna(week):
        return None
    return date.fromisocalendar(int(year), int(week), 1)


def calendar():
    for d in pd.date_range(START, CALENDAR_END):
        yield dict(date_key=d.date(), year=d.year, quarter=d.quarter, month=d.month,
                   day=d.day, week_of_year=d.isocalendar().week,
                   day_of_week=d.isoweekday(), is_weekend=d.weekday() >= 5)


def stores(frame):
    for r in frame.itertuples(index=False):
        yield dict(store_id=r.Store, store_type_id="abcd".index(r.StoreType)+1,
                   assortment_id="abc".index(r.Assortment)+1,
                   competition_distance_m=None if pd.isna(r.CompetitionDistance)
                   else int(r.CompetitionDistance),
                   competition_open_date=first_day(r.CompetitionOpenSinceYear,
                                                   r.CompetitionOpenSinceMonth),
                   has_promo2=r.Promo2, promo2_start_date=monday(r.Promo2SinceYear,r.Promo2SinceWeek),
                   promo_interval_id=None if pd.isna(r.PromoInterval)
                   else INTERVALS.index(r.PromoInterval)+1)


def clean_days(frame, planned):
    dates = pd.to_datetime(frame.Date, format="%Y-%m-%d")
    if not (dates.dt.dayofweek + 1).eq(frame.DayOfWeek).all():
        raise ValueError("Haftanın günü tarih ile tutarsız.")
    data = pd.DataFrame(dict(store_id=frame.Store, is_open=frame.Open.fillna(1).astype(int),
                            promo=frame.Promo, holiday_type_id=frame.StateHoliday.map(holiday),
                            school_holiday=frame.SchoolHoliday.astype(int)))
    if planned:
        data["plan_id"] = frame.Id
        key = "plan_date"
        bounds = FUTURE[1:]
        if not frame.Id.is_unique:
            raise ValueError("Plan kimliği tekrarlanıyor.")
    else:
        data["sales"], data["customers"] = frame.Sales, frame.Customers
        key = "sales_date"
        bounds = START, TEST[2]
    data[key] = dates.dt.date
    if (dates.min().date(), dates.max().date()) != bounds or dates.nunique() != (
            bounds[1]-bounds[0]).days+1:
        raise ValueError("Tarih kapsamı beklenenden farklı.")
    if data.isna().any().any() or data.duplicated(["store_id", key]).any():
        raise ValueError("Eksik değer veya tekrarlanan mağaza-gün.")
    return data.sort_values(["store_id",key], ignore_index=True)


def read_input(directory):
    path = Path(directory)
    shop = list(stores(pd.read_csv(path / "store.csv")))
    results = []
    for planned, name, count, nstores in [(False,"train",1017209,1115),(True,"test",41088,856)]:
        frame = pd.read_csv(path / f"{name}.csv", dtype={"StateHoliday":"str"})
        print(name, "satır", len(frame), "eksik Open", int(frame.Open.isna().sum()))
        data = clean_days(frame, planned)
        if len(data) != count or data.store_id.nunique() != nstores:
            raise ValueError(f"Mağaza veya satır sayısı hatalı: {name}")
        if len(shop)!=1115 or not data.store_id.isin([s["store_id"] for s in shop]).all():
            raise ValueError("Mağaza eşleşmesi hatalı.")
        results.append(data)
    return shop, *results


DOCS = """INSERT INTO sales_docs(doc)
SELECT JSON_OBJECT('date',CAST(v.sales_date AS CHAR),
 'store',JSON_OBJECT('id',v.store_id,'type',v.store_type,'assortment',v.assortment,
 'competition_distance_m',v.competition_distance_m,
 'competition_open_date',CAST(v.competition_open_date AS CHAR),
 'promo2',JSON_OBJECT('active',v.has_promo2,'start_date',CAST(v.promo2_start_date AS CHAR),
 'interval',v.promo_interval)),
 'metrics',JSON_OBJECT('sales',v.sales,'customers',d.customers),
 'flags',JSON_OBJECT('open',v.is_open,'promo',v.promo,'state_holiday',v.holiday_type,
 'school_holiday',v.school_holiday))
FROM v_sales_features v JOIN daily_sales d USING(store_id,sales_date)
WHERE v.store_id BETWEEN :lo AND :hi"""


def ingest(engine, directory, reset=False):
    from sqlalchemy import text

    from .repository import insert, validate_db

    with engine.begin() as c:
        if c.scalar(text("SELECT EXISTS(SELECT 1 FROM daily_sales)")):
            if not reset:
                print("Mevcut veri doğrulandı", validate_db(c))
                return
            if c.scalar(text("SELECT EXISTS(SELECT 1 FROM model_runs)")):
                raise ValueError("Model geçmişi var. Yeniden yükleme için ayrı Compose projesi kullanın.")
            for table in ("sales_docs","planned_store_days","daily_sales","stores","calendar",
                          "holiday_types","promo_intervals","assortment_types","store_types",
                          "benchmark_results"):
                c.execute(text(f"DELETE FROM {table}"))
        shop, history, plan = read_input(directory)
        for table, key, codes, labels in [
            ("store_types","store_type_id","abcd",["A","B","C","D"]),
            ("assortment_types","assortment_id","abc",["Temel","Ekstra","Geniş"]),
            ("holiday_types","holiday_type_id","0abc",["Yok","Resmî tatil","Paskalya","Noel"])
        ]:
            insert(c, table, ({key:i,"code":k,"description":v}
                              for i,(k,v) in enumerate(zip(codes,labels),1)))
        insert(c,"promo_intervals", (dict(promo_interval_id=i,months_label=v)
                                    for i,v in enumerate(INTERVALS,1)))
        insert(c,"calendar",calendar())
        insert(c,"stores",shop)
        def write_days(table, data):
            for start in range(0,len(data),10000):
                insert(c,table,data.iloc[start:start+10000].to_dict("records"))
                if start % 200000 == 0:
                    print(table, min(start+10000,len(data)), "/", len(data), flush=True)
        write_days("planned_store_days", plan)
        for source in ("relational","json"):
            start = perf_counter()
            if source=="relational":
                write_days("daily_sales", history)
            else:
                for lo in range(1,1116,10):
                    c.execute(text(DOCS),dict(lo=lo,hi=lo+9))
                    if lo % 200 == 1:
                        print("sales_docs", min(lo+9,1115), "/ 1115", flush=True)
            elapsed = (perf_counter()-start)*1000
            print(source,round(elapsed),"ms",flush=True)
            insert(c,"benchmark_results",[dict(experiment="ingest_time",storage_type=source,
                   repetition=1,duration_ms=elapsed,row_count=len(history),extra="{}")])
        print(validate_db(c))
