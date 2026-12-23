import plotly.graph_objects as go
import plotly.io as pio

ACTUAL, PRED, PROMO = "#80B7DE", "#B7A4E2", "#DAAE68"
RED, GREEN = "#EF918D", "#83CEB0"
PALETTE = [ACTUAL, PRED, PROMO, "#82BCB5"]
TYPES = dict(zip("abcd", PALETTE))
DAYS = dict(enumerate(["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"], 1))
CSS = """
<style>
[data-testid="stHeader"] {background:transparent}
[data-testid="stMainBlockContainer"] {max-width:1580px;padding-top:3rem}
[data-testid="stSidebar"] {border-right:1px solid #2d3743}
[data-testid="stSidebarNav"] {padding-top:1.6rem}
[data-testid="stSidebarNav"] a,[data-testid="stVerticalBlockBorderWrapper"] {border-radius:4px}
[data-testid="stAppViewContainer"],h1,h2,h3,.k,.section,.note {
  font-family:"Segoe UI",Arial,sans-serif;letter-spacing:normal}
h1 {font-size:1.8rem;font-weight:600;padding:0 0 .6rem}
.metrics,.k {container-type:inline-size}
.figures {display:grid;gap:1px;background:#35404c;border:1px solid #35404c;
          border-radius:4px;overflow:hidden;margin:.25rem 0}
.n2 {grid-template-columns:repeat(2,1fr)}
.n4 {grid-template-columns:repeat(4,1fr)}
.n5 {grid-template-columns:repeat(5,1fr)}
.n7 {grid-template-columns:repeat(7,1fr)}
.k {background:#19212b;padding:14px 15px;min-width:0;font-variant-numeric:tabular-nums}
.k small {display:block;font-size:.9rem;color:#d0d9e1}
.k b {display:block;font-weight:600;line-height:1.4;margin:.25rem 0;white-space:nowrap;
      font-size:clamp(.95rem,12cqi,1.44rem)}
.note {font-size:.83rem;line-height:1.45;color:#adbaca}
.note:empty {display:none}
.section {font-size:1.08rem;font-weight:600;margin:.35rem 0 .18rem}
@container (max-width:1050px) {.n7 {grid-template-columns:repeat(4,1fr)}}
@container (max-width:850px) {.n5 {grid-template-columns:repeat(3,1fr)}}
@container (max-width:700px) {.n4,.n7 {grid-template-columns:repeat(2,1fr)}}
@container (max-width:535px) {.n5 {grid-template-columns:repeat(2,1fr)}}
@container (max-width:350px) {.figures {grid-template-columns:1fr}}
</style>"""


def theme():
    axis = dict(gridcolor="#2B3641", zeroline=False, automargin=True)
    pio.templates["sales"] = go.layout.Template(layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#CBD5E1", size=13),
        xaxis=axis, yaxis=axis, colorway=PALETTE, hovermode="x unified", separators=",.",
        legend=dict(orientation="h", y=1.04, x=1, xanchor="right", yanchor="bottom"),
        margin=dict(l=12, r=12, t=50, b=20), hoverlabel=dict(bgcolor="#1A222D")))
    pio.templates.default = "sales"
