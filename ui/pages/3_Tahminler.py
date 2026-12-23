import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.api_client import get
from ui.components import cards, context, delta_badge, draw, empty_state, euro, heat, section_header
from ui.theme import GREEN, RED

s = get("/forecasts/summary",store_type=context()["store_type"])
if not s["n_stores"]:
    empty_state()
scope = f"{s['n_stores']} mağaza · {s['n_days']} gün · 01.08 – 17.09.2015"
paired = f"{s['n_stores_compared']} ortak mağaza · 48 gün · {s['excluded_stores']} hariç"


def change(key):
    return delta_badge(s["matched_total"]/s[key]-1 if s[key] else None)


cards(("Toplam tahmin",euro(s["total"]),scope),("Karşılaştırılabilir satış",euro(s["matched_total"]),paired),
      ("Geçen yıla göre",change("prior_total"),"364 gün önce · ortak küme"),
      ("Son 48 güne göre",change("recent_total"),"14 Haziran – 31 Temmuz · ortak küme"))
section_header("Mağaza tipine göre haftalık tahmin",scope+" · ilk ve son hafta kısmi")
heat(pd.DataFrame(s["store_type_weekly"]),"store_type","period","predicted")
d = pd.DataFrame(s["store_summaries"])
valid = d.dropna(subset=["change_rate"]).sort_values("change_rate")
for col,group,title in zip(st.columns(2),[valid.tail(10),valid.head(10)],["En yüksek","En düşük"]):
    with col:
        section_header(title+" 10 değişim",paired+" · geçen yılın eş günleri")
        if len(group):
            fig = go.Figure(go.Bar(y="№ "+group.store_id.astype(str),x=group.change_rate,orientation="h",
                     marker_color=[GREEN if n>=0 else RED for n in group.change_rate]))
            fig.update_xaxes(tickformat=".1%")
            draw(fig)
        else:
            st.info("Ortak mağaza yok.")
section_header("Mağaza bazında tahmin",scope)
search = st.text_input("Mağaza numarasına göre filtrele")
table = d[d.store_id.astype(str).str.contains(search,regex=False)].rename(columns={
    "store_id":"Mağaza","store_type":"Tip","predicted":"Tahmin (€)","n_days":"Gün",
    "prev_year":"Geçen yıl (€)","recent":"Son dönem (€)","change_rate":"Değişim oranı"})
st.dataframe(table,use_container_width=True,hide_index=True)
st.download_button("CSV indir",table.to_csv(index=False).encode("utf-8-sig"),"tahminler.csv","text/csv")
