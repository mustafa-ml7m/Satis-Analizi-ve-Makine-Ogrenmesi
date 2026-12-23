import pandas as pd
import plotly.express as px
import streamlit as st

from ui.api_client import get
from ui.components import draw, empty_state, number, section_header

d = pd.DataFrame(get("/benchmarks/summary"))
if d.empty or "full_fetch" not in d.experiment.values:
    empty_state("Önce benchmark komutunu çalıştırın.")
d["Kaynak"] = d.storage_type.map({"relational":"İlişkisel","json":"JSON","json_indexed":"İndeksli JSON"})
d["Deney"] = d.experiment.map({"full_fetch":"Tam okuma","store_range_fetch":"Mağaza aralığı",
    "monthly_aggregate":"Aylık toplam","preprocess":"Ön işleme","ingest_time":"Yükleme"})
section_header("İşlem süresi","Ortalama ± standart sapma · ilk ısınma sorgusu hariç")
log = st.toggle("Logaritmik eksen",value=True)
timed = d.dropna(subset=["mean_ms"])
draw(px.bar(timed,x="Deney",y="mean_ms",error_y="std_ms",color="Kaynak",log_y=log,
            labels={"mean_ms":"Süre (ms)"},barmode="group"),420)
st.dataframe(timed[["Deney","Kaynak","n","mean_ms","median_ms","std_ms"]],hide_index=True,use_container_width=True)
a,b = st.columns(2)
with a:
    section_header("Depolama","MySQL · veri ve indeksler")
    sizes = d[d.experiment=="storage_size_mb"].copy()
    sizes["MiB"] = sizes.extra.map(lambda x:x["mb"])
    draw(px.bar(sizes,x="Kaynak",y="MiB",color="Kaynak").update_layout(showlegend=False))
with b:
    section_header("Aynı model, iki kaynak","Ayrılmış test · aynı mağaza-günler")
    metrics = pd.DataFrame([dict(Kaynak=r.Kaynak,**r.extra)
                            for r in d[d.experiment=="model_metrics"].itertuples()])
    st.dataframe(metrics,hide_index=True,use_container_width=True)
    if len(metrics)==2:
        delta = abs(metrics.rmspe.iloc[0]-metrics.rmspe.iloc[1])
        st.info(f"Kaynaklar arasındaki RMSPE farkı {number(delta,5)}.")
    speeds = timed[timed.experiment=="store_range_fetch"].set_index("storage_type").median_ms
    if "json_indexed" in speeds and speeds.json_indexed>0:
        st.caption(f"Mağaza sorgusunda indekssiz / indeksli JSON medyan süre oranı {number(speeds.json/speeds.json_indexed,2)}.")
with st.expander("MySQL sorgu planları"):
    for item in timed.itertuples():
        if "explain" in item.extra:
            st.write(item.Deney+" · "+item.Kaynak)
            st.dataframe(item.extra["explain"],hide_index=True)
