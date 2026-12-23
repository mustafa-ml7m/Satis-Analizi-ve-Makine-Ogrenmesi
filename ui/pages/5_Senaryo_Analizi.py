from datetime import date, timedelta

import pandas as pd
import streamlit as st

from ui.api_client import get, request
from ui.components import cards, empty_state, euro, section_header, store_choice, timeline

if not st.session_state.active:
    empty_state()
sid = store_choice()
n = st.slider("Tahmin ufku (gün)",7,48,14)
with st.form("scenario"):
    a,b = st.columns(2)
    start = a.date_input("Başlangıç",date(2015,8,1),min_value=date(2015,8,1),
        max_value=date(2015,12,31)-timedelta(days=n-1),format="DD.MM.YYYY")
    labels = {"plan":"Mevcut plan","all_on":"Her açık gün promosyon var","all_off":"Promosyon yok"}
    policy = b.selectbox("Promosyon politikası",list(labels),format_func=labels.get)
    if st.form_submit_button("Tahmin Et",type="primary"):
        r = request("/scenarios",body=dict(store_id=sid,horizon_days=n,start_date=str(start),promo_policy=policy))
        st.success(f"Veritabanına kaydedildi (id: {r['scenario_id']}) · Model {r['run_id']}")
        if r["plan_coverage"]!="full":
            st.warning(("Kısmi plan. " if r["plan_coverage"]=="partial" else "Plan yok. ")+" ".join(r["assumptions"]))
        cards(("Toplam tahmin",euro(r["total_predicted"]),f"Mağaza {sid} · {n} gün"),
              ("Promosyon farkı",euro(r["promo_difference"]),r["promo_difference_label"]))
        section_header("Günlük tahmin",f"Mağaza {sid} · {start} · {n} gün")
        f = pd.DataFrame(r["days"]).rename(columns={"forecast_date":"period","predicted_sales":"total_sales"})
        timeline(pd.DataFrame(),f)
section_header("Son 20 senaryo","MySQL kayıtları · tüm mağazalar")
recent = get("/scenarios")
if recent:
    st.dataframe(recent,hide_index=True,use_container_width=True)
else:
    st.info("Henüz senaryo çalıştırılmadı.")
