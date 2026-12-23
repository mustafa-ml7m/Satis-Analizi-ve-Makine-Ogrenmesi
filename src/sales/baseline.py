import numpy as np
import pandas as pd


class SeasonalNaive:
    keys = [["store_id","day_of_week","promo"],["store_id","day_of_week"],
            ["store_id","promo"],["store_type","day_of_week","promo"]]

    def fit(self, history, cutoff):
        end = pd.Timestamp(cutoff)
        h = history.loc[(history.sales_date<=end)&history.is_open.eq(1)&history.sales.gt(0)]
        if h.empty:
            raise ValueError("Referans model için geçmiş bulunamadı.")
        recent = h[h.sales_date> end-pd.Timedelta(weeks=8)]
        self.tables = []
        for i, keys in enumerate(self.keys):
            stats = (h if i==2 else recent).groupby(keys).sales.agg(["median","size"])
            self.tables.append(stats.loc[stats["size"]>=(2 if i<2 else 1),"median"])
        self.global_median = h.sales.median()
        return self

    def predict_levels(self, df):
        result = np.full(len(df),np.nan)
        levels = np.full(len(df),5)
        for i,(keys,table) in enumerate(zip(self.keys,self.tables),1):
            values = table.reindex(pd.MultiIndex.from_frame(df[keys])).to_numpy()
            use = np.isnan(result)&np.isfinite(values)
            result[use] = values[use]
            levels[use] = i
        return np.log1p(np.nan_to_num(result,nan=self.global_median)),levels
