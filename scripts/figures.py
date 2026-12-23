"""Draw the measured series and importance scores at print resolution."""
import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from results import DOC, EXPS, SOURCES, num

FONT = Path("C:/Windows/Fonts" if os.name=="nt" else "/usr/share/fonts/truetype/dejavu")
REG, BOLD, MONO = ([FONT/f for f in ("arial.ttf","arialbd.ttf","consola.ttf")] if os.name=="nt"
                   else [FONT/f for f in ("DejaVuSans.ttf","DejaVuSans-Bold.ttf","DejaVuSansMono.ttf")])
NAVY, INK, BLUE, VIOLET, TEAL = "#112647","#405778","#234cc5","#7348ba","#007f7f"


class Plot:
    def __init__(self, height, title, subtitle):
        self.im = Image.new("RGB",(1600,height),"#f2f6fc")
        self.d = ImageDraw.Draw(self.im)
        self.label(48,32,title,40,NAVY,True)
        self.label(48,96,subtitle,27)

    def label(self,x,y,s,size=26,color=INK,bold=False,anchor="lt"):
        font = ImageFont.truetype(str(BOLD if bold else REG),size)
        self.d.text((x,y),s,font=font,fill=color,anchor=anchor)


def figures(d,m):
    pairs=d["backtest"]
    p=Plot(680,"Günlük toplam satış  /  milyon €","14 Haziran – 31 Temmuz 2015   •   Açık ve pozitif satışlı mağazalar")
    maximum=math.ceil(max(float(r[k]) for k in ("actual","predicted") for r in pairs)/1e6)
    step=math.ceil(maximum/5)
    maximum=math.ceil(maximum/step)*step
    for j in range(0,maximum+1,step):
        y=580-395*j/maximum
        p.d.line((120,y,1520,y),"#ced9eb",2)
        p.label(96,y,str(j),26,anchor="rm")
    for i in [0,7,14,21,28,35,42,47]:
        p.label(120+i*1400/47,618,".".join(pairs[i]["sales_date"][5:].split("-")[::-1]),anchor="mt")
    for off,key,label,color in [(1030,"actual","Gerçek",TEAL),(1290,"predicted","Tahmin",VIOLET)]:
        p.d.line((off,60,off+68,60),color,9)
        p.label(off+82,60,label,31,color,True,"lm")
        p.d.line([(120+i*1400/47,580-float(r[key])/1e6*395/maximum)
                  for i,r in enumerate(pairs)],color,6,joint="curve")
    p.im.save(DOC/"backtest.png")
    ranks=[r for r in d["importance"] if r["run_id"]==m["run_id"]][:10]
    if not ranks:
        raise ValueError("Aktif model için önem skoru yok.")
    p=Plot(760,"İlk 10 model girdisi",("Sütun karıştırıldığında log satış R² değerindeki ortalama azalma  •  5 tekrar"
        if m["algorithm"]=="hist_gradient_boosting" else "Ridge katsayılarının mutlak değeri"))
    largest=max(abs(float(r["importance"])) for r in ranks) or 1
    for i,r in enumerate(ranks):
        y=185+i*56
        p.label(48,y,r["feature_name"],28,anchor="lm")
        w=825*abs(float(r["importance"]))/largest
        p.d.rounded_rectangle((545,y-14,545+w,y+14),9,fill=BLUE if i<3 else "#7694da")
        p.label(1540,y,num(r["importance"],5),28,INK,True,"rm")
    p.im.save(DOC/"importance.png")
    p=Plot(660,"Sorgu ve ön işleme medyanları","Milisaniye  •  Logaritmik ölçek  •  Isınma sorguları hariç")
    colors=[BLUE,TEAL,VIOLET]
    for i,name in enumerate(SOURCES.values()):
        x=[710,1000,1220][i]
        p.d.ellipse([x,50,x+22,72],colors[i])
        p.label(x+36,48,name,28,INK,True)
    rows=[r for r in d["benchmark"] if r["n"]>1]
    low=math.floor(math.log10(min(r["median_ms"] for r in rows)))
    high=math.ceil(math.log10(max(r["median_ms"] for r in rows)))
    def x(value):
        return 345+(value-low)*1160/(high-low)
    for k in range(low,high+1):
        p.d.line([x(k),170,x(k),565],"#cbd7e7",2)
        p.label(x(k),590,num(10**k,max(0,-k)),25,anchor="mt")
    for i,(exp,label) in enumerate(list(EXPS.items())[1:]):
        y=220+i*98
        p.label(44,y,label,28,anchor="lm")
        p.d.line([345,y,1505,y],"#cbd7e7",2)
        for r in rows:
            if r["experiment"]==exp:
                j=list(SOURCES).index(r["storage_type"])
                a,b=x(math.log10(r["median_ms"])),y+(j-1)*21
                p.d.ellipse([a-12,b-12,a+12,b+12],colors[j])
    p.im.save(DOC/"benchmark.png")
