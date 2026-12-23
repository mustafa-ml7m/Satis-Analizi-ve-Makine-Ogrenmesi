from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.api_client import get
from ui.theme import ACTUAL, GREEN, PRED, PROMO, RED

MODELS = {"hist_gradient_boosting":"HGB","seasonal_naive":"Mevsimsel referans","ridge":"Ridge"}


def number(x,digits=0):
    if x is None or pd.isna(x):
        return "—"
    return f"{x:,.{digits}f}".translate(str.maketrans(",.",".,"))


def euro(x):
    return number(x)+"\u00a0€" if x is not None else "—"


def pct(x):
    return "%"+number(100*x,2) if x is not None else "—"


def delta_badge(x):
    if x is None:
        return "—"
    return f'<span style="color:{GREEN if x>=0 else RED}">{"+" if x>=0 else "−"}{pct(abs(x))}</span>'


def kpi_card(label,value,note=""):
    return (f'<div class="k"><small>{escape(label)}</small><b>{value}</b>'
            f'<div class="note">{escape(str(note))}</div></div>')


def cards(*items):
    content = "".join(kpi_card(*entry) for entry in items)
    st.markdown(f'<div class="metrics"><div class="figures n{len(items)}">{content}</div></div>',
                unsafe_allow_html=True)


def section_header(title,note=""):
    st.markdown(f'<div class="section">{escape(title)}</div><div class="note">{escape(note)}</div>',
                unsafe_allow_html=True)


def empty_state(note="Önce pipeline'ı çalıştırın."):
    st.info(note)
    st.stop()


def context():
    return st.session_state["filters"]


def store_choice():
    stores = get("/stores",store_type=context()["store_type"],limit=1115)
    if not stores:
        empty_state("Filtreye uygun mağaza yok.")
    return st.selectbox("Mağaza ara",[s["store_id"] for s in stores],
                        format_func=lambda x:f"Mağaza {x}")


def draw(fig,height=325,money=False,timeline=False):
    if money:
        fig.update_yaxes(ticksuffix=" €",tickformat=",.0f")
    if timeline:
        buttons = [dict(count=n,label=f"{n}A",step="month",stepmode="backward") for n in [1,3,6]]
        buttons.extend([dict(count=1,label="1Y",step="year",stepmode="backward"),
                        dict(step="all",label="Tümü")])
        fig.update_xaxes(type="date",rangeslider=dict(visible=True,thickness=.09),
                         rangeselector=dict(buttons=buttons,bgcolor="#283341",activecolor="#3c5872"))
    fig.update_layout(height=height)
    st.plotly_chart(fig,use_container_width=True,theme=None,config={"displaylogo":False})


def line(fig,x,y,name,color=ACTUAL):
    fig.add_trace(go.Scatter(x=x,y=y,mode="lines",line=dict(color=color,width=2.2),
        name=name,hovertemplate="%{y:,.0f} €<extra>%{fullData.name}</extra>"))


def timeline(history,future,average=False,gap=False):
    fig = go.Figure()
    col = "per_store" if average else "total_sales"
    if len(history):
        line(fig,history.period,history[col],"Gerçek")
        if "promo" in history:
            p = history[history.promo==1]
            fig.add_scatter(x=p.period,y=p[col],mode="markers",marker=dict(size=4,color=PROMO),
                            name="Promosyon")
    if len(future):
        factor = future.n_stores if average else 1
        for k,fill in [("lower_bound",None),("upper_bound","tonexty")]:
            fig.add_scatter(x=future.period,y=future[k]/factor,line=dict(width=0),
                mode="lines",fill=fill,fillcolor="rgba(183,164,226,.2)",hoverinfo="skip",
                showlegend=bool(fill),name="Tahmin aralığı")
        line(fig,future.period,future[col],"Tahmin",PRED)
    if gap:
        fig.add_vrect(x0="2014-07-01",x1="2014-12-31",fillcolor=PROMO,opacity=.075,line_width=0)
    draw(fig,425,money=True,timeline=True)


def heat(data,row,column,value):
    matrix = data.pivot(index=row,columns=column,values=value)
    fig = go.Figure(go.Heatmap(z=matrix.values,x=matrix.columns.astype(str),y=matrix.index.astype(str),
        colorscale=["#1d2a38","#375b77","#6394b8","#afd7ee"],xgap=3,ygap=3,
        hovertemplate="%{y} · %{x}<br>%{z:,.0f} €<extra></extra>",showscale=False))
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(type="category")
    fig.update_yaxes(type="category")
    draw(fig,250)
