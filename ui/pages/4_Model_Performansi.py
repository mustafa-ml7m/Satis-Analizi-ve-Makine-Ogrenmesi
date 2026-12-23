import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ui.api_client import get
from ui.components import MODELS, cards, draw, empty_state, euro, line, number, pct, section_header, store_choice
from ui.theme import DAYS, PRED, RED

m = st.session_state.active
if not m:
    empty_state()
path = f"/models/{m['run_id']}"
note = f"{MODELS[m['algorithm']]} · 14 Haziran – 31 Temmuz 2015 · {number(m['n_test'])} açık mağaza-gün"
st.caption(note)
cards(("RMSPE",pct(m["rmspe"])),("MAE",euro(m["mae"])),("RMSE",euro(m["rmse"])),
      ("MAPE",pct(m["mape"])),("WAPE",pct(m["wape"])),("R²",number(m["r2"],3)),
      ("Kapsama",pct(m["interval_coverage_test"])))
msg = "Referansa göre iyileşme %"+number(m["baseline_improvement_pct"],2)
if m["target_met"]:
    st.success(msg+" · %10 hedefine ulaşıldı")
else:
    st.info(msg+" · %10 hedefinin altında")
cv = pd.DataFrame(get("/models/cv-results"))
section_header("Model seçimi","Üç doğrulama penceresinin ortalama RMSPE değeri en düşük aday seçilir.")
if len(cv):
    def candidate(row):
        p = json.loads(row.params)
        return MODELS[row.algorithm]+" "+str(p.get("alpha",""))+(
            f" {p['learning_rate']} / {p['max_leaf_nodes']}" if "learning_rate" in p else "")
    cv["Aday"] = cv.apply(candidate,axis=1)
    cv["Pencere"] = cv.fold_no.astype(str)
    draw(px.bar(cv,x="Aday",y="rmspe",color="Pencere",barmode="group").update_yaxes(tickformat=".1%"))
sid = store_choice() if st.toggle("Tek mağaza incele") else None
bt = pd.DataFrame(get(path+"/backtest",store_id=sid))
scope = f"Mağaza {sid}" if sid else "Tüm mağazalar · günlük toplamlar"
if len(bt):
    section_header("Geçmiş test",scope+" · "+note)
    fig = go.Figure()
    line(fig,bt.period,bt.actual_sales,"Gerçek")
    line(fig,bt.period,bt.predicted_sales,"Tahmin",PRED)
    draw(fig,380,True,True)
    a,b = st.columns(2)
    with a:
        section_header("Gerçek ve tahmin",scope)
        end = max(bt.actual_sales.max(),bt.predicted_sales.max())
        fig = px.scatter(bt,x="actual_sales",y="predicted_sales",labels={"actual_sales":"Gerçek","predicted_sales":"Tahmin"})
        fig.add_shape(type="line",x0=0,y0=0,x1=end,y1=end,line=dict(color=PRED,dash="dot"))
        draw(fig)
    with b:
        section_header("Kalıntı dağılımı",scope+" · gerçek − tahmin (€)")
        draw(go.Figure(go.Histogram(x=bt.residual,marker_color=PRED)))
else:
    st.info("Bu seçimde test kaydı yok.")
for col,dim,title in zip(st.columns(2),["store_type","day_of_week"],["Mağaza tipi","Haftanın günü"]):
    with col:
        section_header(title+" · RMSPE",note)
        e = pd.DataFrame(get(path+"/error-breakdown",dimension=dim))
        if len(e):
            x = e.label if dim=="store_type" else e.label.astype(int).map(DAYS)
            draw(go.Figure(go.Bar(x=x,y=e.rmspe,marker_color=RED)).update_yaxes(tickformat=".1%"))
imp = pd.DataFrame(get(path+"/feature-importances"))
section_header("En etkili özellikler",note)
if len(imp):
    draw(go.Figure(go.Bar(x=imp.importance[::-1],y=imp.feature_name[::-1],orientation="h")),450)
else:
    st.info("Bu model için önem puanı yok.")
runs = pd.DataFrame(get("/models"))
section_header("Eğitim geçmişi","Tüm sürümler · ayrılmış test")
runs["Model"] = runs.algorithm.map(MODELS)+" #"+runs.run_id.astype(str)
draw(px.bar(runs,x="Model",y="rmspe",color="data_source",barmode="group",
            labels={"data_source":"Kaynak","rmspe":"RMSPE"}))
st.dataframe(runs[["Model","data_source","cv_rmspe_mean","rmspe","mae","rmse","mape","wape","r2","created_at"]],
             hide_index=True,use_container_width=True)
