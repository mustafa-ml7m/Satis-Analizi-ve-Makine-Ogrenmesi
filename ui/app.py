from datetime import date

import streamlit as st

from ui.api_client import get
from ui.components import MODELS
from ui.theme import CSS, theme

st.set_page_config(page_title="Rossmann | Satış analizi",layout="wide")
theme()
st.markdown(CSS,unsafe_allow_html=True)
pages = [
    ("Genel_Bakis","Genel Bakış"),
    ("Magaza_Analizi","Mağaza Analizi"),
    ("Tahminler","Tahminler"),
    ("Model_Performansi","Model Performansı"),
    ("Senaryo_Analizi","Senaryo Analizi"),
    ("Veri_Yapisi","Veri Yapısı Karşılaştırması"),
    ("Sistem_Mimarisi","Sistem Mimarisi")
]
page = st.navigation([st.Page(f"pages/{i}_{key}.py",title=label)
                      for i,(key,label) in enumerate(pages,1)])
with st.sidebar:
    st.markdown("**Filtreler**")
    typ = st.selectbox("Mağaza tipi",[None,"a","b","c","d"],format_func=lambda x:x.upper() if x else "Tümü")
    interval = st.date_input("Geçmiş satış dönemi",(date(2013,1,1),date(2015,7,31)),
                             min_value=date(2013,1,1),max_value=date(2015,7,31),format="DD.MM.YYYY")
    if len(interval)!=2:
        st.info("Bitiş tarihini seçin.")
        st.stop()
    st.session_state.filters = dict(store_type=typ,start=str(interval[0]),end=str(interval[1]))
    st.caption("Tarih filtresi geçmiş satış grafiklerini etkiler. Test ve plan dönemleri sabittir.")
    if st.button("Verileri yenile",use_container_width=True):
        st.cache_data.clear()
    active = get("/models/active")
    st.session_state.active = active
    if active:
        st.caption(f'Aktif model · {MODELS[active["algorithm"]]} · Sürüm {active["run_id"]}')
    else:
        st.info("Aktif model bekleniyor.")
st.caption("Rossmann · Almanya mağazaları")
st.title(page.title)
with st.spinner("Veriler alınıyor…"):
    page.run()
