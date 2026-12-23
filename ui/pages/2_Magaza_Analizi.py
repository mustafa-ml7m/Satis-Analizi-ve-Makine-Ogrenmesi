import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.api_client import get
from ui.components import cards, context, draw, euro, number, section_header, store_choice, timeline
from ui.theme import ACTUAL, DAYS, PROMO

sid = store_choice()
p = context()
s = get(f"/stores/{sid}")
cards(("Mağaza tipi",s["store_type"].upper()),("Çeşit",s["assortment_name"]),
      ("Rakip mesafesi",number(s["competition_distance_m"])+" m"),
      ("Promo2","Var" if s["has_promo2"] else "Yok",s["promo_interval"] or ""),
      ("Günlük ortalama",euro(s["daily_average"]),"Tüm açık günler"))
h = pd.DataFrame(get(f"/stores/{sid}/history",start=p["start"],end=p["end"])).rename(
    columns={"sales_date":"period","sales":"total_sales"})
f = get("/forecasts",store_id=sid)
if f["coverage_warning"]:
    st.warning(f["coverage_warning"])
section_header("Satış eğrisi",f"Mağaza {sid} · {len(h)} geçmiş gün · {len(f['points'])} plan günü")
timeline(h,pd.DataFrame(f["points"]))
if len(h):
    a,b = st.columns(2)
    h = h[h.is_open==1]
    with a:
        section_header("Gün profili",f"Mağaza {sid} · açık günler")
        g = h.groupby("day_of_week").total_sales.mean()
        draw(go.Figure(go.Bar(x=g.index.map(DAYS),y=g.values)),money=True)
    with b:
        section_header("Promosyon ve satış dağılımı",f"Mağaza {sid} · açık günler")
        draw(go.Figure([go.Box(y=h[h.promo==i].total_sales,name=label,marker_color=color)
             for i,label,color in [(0,"Normal",ACTUAL),(1,"Promosyon",PROMO)]]),money=True)
else:
    st.info("Seçilen tarih aralığında kayıt yok.")
