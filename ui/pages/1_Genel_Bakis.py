import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.api_client import get
from ui.components import cards, context, delta_badge, draw, empty_state, euro, heat, pct, section_header, timeline
from ui.theme import ACTUAL, DAYS, TYPES

p = context()
k = get("/stats/overview",**p)
if not k["n_stores"]:
    empty_state("Geçmiş satış bulunamadı. Tarih aralığını ve veri yüklemesini kontrol edin.")
active = st.session_state.active
cards(("Toplam satış",euro(k["total_sales"]),f'{k["n_stores"]} mağaza'),
      ("Günlük ortalama",euro(k["daily_average"]),"Seçili dönem"),
      ("Yıllık büyüme",delta_badge(k["growth"]),f'{k["n_stores_compared"]} ortak mağaza · 212 gün'),
      ("Promosyon farkı",delta_badge(k["promo_difference"]),"Açık günler · gözlemsel"),
      ("Model RMSPE",pct(active["rmspe"] if active else None),"Ayrılmış test · tüm tipler"))
st.caption(f"Yıllık büyüme ocak–temmuz 2015 ile 2014'ü karşılaştırır. {k['excluded_stores']} mağaza dışarıda.")
with st.container(border=True):
    left,right = st.columns([2,1])
    average = right.radio("Haftalık satış",["Toplam","Mağaza başına"],horizontal=True,index=0)=="Mağaza başına"
    h = pd.DataFrame(get("/stats/timeseries",granularity="week",scope="forecast_stores",**p))
    f = pd.DataFrame(get("/forecasts",granularity="week",store_type=p["store_type"])["points"])
    if h.empty:
        empty_state("Bu filtrede plan kapsamına giren satış yok.")
    with left:
        section_header("Haftalık satış ve gelecek planı",
            f"Plan kapsamı · haftalık {h.n_stores.min()}–{h.n_stores.max()} mağaza · {p['start']} – {p['end']}")
    if f.empty:
        st.info("Tahmin için önce pipeline'ı çalıştırın.")
    timeline(h,f,average,gap=p["start"]<="2014-12-31" and p["end"]>="2014-07-01")
    st.caption("Gölgeli dönemde zincirin 180 mağazasında veri yok. Mor seri 1 Ağustos – 17 Eylül 2015 planıdır. Sınır haftaları kısmi olabilir.")
a,b,c = st.columns([1,1.4,1])
for place,dim,title in [(a,"day_of_week","Haftanın günleri"),(b,"year_month","Aylık mevsimsellik"),
                        (c,"store_type","Satış payı")]:
    d = pd.DataFrame(get("/stats/breakdown",dimension=dim,**p))
    with place,st.container(border=True):
        section_header(title,f"{k['n_stores']} mağaza · seçili dönem")
        if dim=="day_of_week":
            draw(go.Figure(go.Bar(x=d.label.astype(int).map(DAYS),y=d.average,marker_color=ACTUAL)),250,True)
        elif dim=="year_month":
            d["year"],d["month"] = d.label.str[:4],d.label.str[5:]
            heat(d,"year","month","total_sales")
        else:
            draw(go.Figure(go.Pie(labels=d.label,values=d.total_sales,hole=.68,
                                marker_colors=d.label.map(TYPES))),250)
