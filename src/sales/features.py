import numpy as np
import pandas as pd

HISTORY = ["store_mean_log_sales","store_dow_mean_log_sales","store_promo_ratio","store_history_days"]
NUM = ["day_of_week","day","month","week_of_year","year","is_weekend","quarter","promo",
       "school_holiday","competition_distance_m","competition_open_months",
       "promo2_active_months","is_promo2_month",*HISTORY]
CAT = ["holiday_type","store_type","assortment"]
FEATURES = NUM+CAT
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sept Oct Nov Dec".split()


def engineering(df):
    d = df.copy()
    def months(start):
        return ((d.year-start.dt.year)*12 + d.month-start.dt.month).clip(lower=0)
    d["competition_open_months"] = months(d.competition_open_date)
    d["promo2_active_months"] = months(d.promo2_start_date).where(d.has_promo2==1,0).fillna(0)
    d["is_promo2_month"] = 0
    for label in d.promo_interval.dropna().unique():
        active = [MONTHS.index(m)+1 for m in label.split(",")]
        d.loc[d.promo_interval.eq(label) & d.month.isin(active),"is_promo2_month"] = 1
    return d


def past(history_df,cutoff):
    history = history_df.loc[(history_df.sales_date<=pd.Timestamp(cutoff)) &
                             history_df.is_open.eq(1) & history_df.sales.gt(0),
                             ["store_id","sales_date","day_of_week","promo","sales"]]
    if history.duplicated(["store_id","sales_date"]).any():
        raise ValueError("Tekrarlanan mağaza-gün.")
    return history.sort_values(["store_id","sales_date"]).assign(log=lambda h: np.log1p(h.sales))


def freeze(history):
    by_shop = history.groupby("store_id")
    stats = by_shop.log.agg(["mean","size"])
    means = history.groupby(["store_id","promo"]).sales.mean().unstack().reindex(columns=[0,1])
    stats["store_promo_ratio"] = means[1] / means[0]
    stats = stats.rename(columns={"mean":HISTORY[0],"size":HISTORY[3]})
    days = history.groupby(["store_id","day_of_week"]).log.mean().rename(HISTORY[1])
    return days.reset_index().merge(stats[stats.store_history_days>=28],
                                    on="store_id",how="right").set_index(["store_id","day_of_week"])


def apply_frozen(df, frozen):
    d = df.join(frozen[[HISTORY[1]]],on=["store_id","day_of_week"])
    shops = frozen.drop(columns=HISTORY[1]).groupby(level=0).first()
    return d.join(shops,on="store_id")


def expanding(h):
    h = h.copy()
    shops = h.groupby("store_id",sort=False)
    days = h.groupby(["store_id","day_of_week"],sort=False)
    count = shops.cumcount()
    h[HISTORY[0]] = (shops.log.cumsum()-h.log) / count.replace(0,np.nan)
    h[HISTORY[1]] = (days.log.cumsum()-h.log) / days.cumcount().replace(0,np.nan)
    averages = []
    for p in (0,1):
        flag = h.promo.eq(p).astype(int)
        amount = h.sales*flag
        n = flag.groupby(h.store_id).cumsum()-flag
        averages.append((amount.groupby(h.store_id).cumsum()-amount)/n.replace(0,np.nan))
    h[HISTORY[2]] = averages[1]/averages[0]
    h[HISTORY[3]] = count.astype(float)
    h.loc[count<28,HISTORY] = np.nan
    return h.set_index(["store_id","sales_date"])[HISTORY]


def build_history_features(df, cutoff, history_df):
    """Use shifted expanding statistics in-sample and fixed summaries out-of-sample."""
    h = past(history_df,cutoff)
    mask = df.sales_date<=pd.Timestamp(cutoff)
    pieces = []
    if mask.any():
        pieces.append(df.loc[mask].join(expanding(h),on=["store_id","sales_date"]))
    if (~mask).any():
        pieces.append(apply_frozen(df.loc[~mask],freeze(h)))
    return pd.concat(pieces).reindex(df.index)


def prep(hgb):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

    distance = make_pipeline(SimpleImputer(strategy="median",keep_empty_features=True),
                             FunctionTransformer(np.log1p,feature_names_out="one-to-one"),
                             StandardScaler())
    numeric = "passthrough" if hgb else make_pipeline(
        SimpleImputer(strategy="median",add_indicator=True,keep_empty_features=True),StandardScaler())
    return ColumnTransformer([
        ("distance",distance,["competition_distance_m"]),
        ("numeric",numeric,[k for k in NUM if k!="competition_distance_m"]),
        ("category",OneHotEncoder(handle_unknown="ignore",sparse_output=False),CAT)
    ],verbose_feature_names_out=False)
