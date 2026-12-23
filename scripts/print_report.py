"""Typeset the project's Markdown report using embedded Turkish fonts."""
import re
from pathlib import Path

import pypdfium2
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from figures import NAVY, BLUE, INK, REG, BOLD, MONO
from results import DOC

for key, path in zip("ABM",[REG,BOLD,MONO]):
    pdfmetrics.registerFont(TTFont(key,str(path)))

W,H=A4
X=44
WIDTH=W-2*X
BREAKS=("## 3.","## 4.","### 4.1.","### 4.2.","### Test","### Özellikler",
        "### 4.4.","### İndeks","### 4.5.","## 5.","## 6.")
WIDTHS={2:[.34,.66],4:[.28,.24,.24,.24],6:[.224,.187,.063,.176,.19,.16],
        9:[.132,.101,.108,.114,.114,.103,.102,.088,.138]}


def render():
    md=DOC/"RAPOR.md"
    pdf=DOC/"RAPOR.pdf"
    lines=md.read_text(encoding="utf8").splitlines()
    if "[SONUÇ]" in "\n".join(lines):
        raise ValueError("Ölçüm sonuçları eksik.")
    c=Canvas(str(pdf), pagesize=A4)
    c.setTitle(lines[0][2:])
    c.setAuthor(lines[4].split("—")[-1].strip())
    def put(x,y,s,size=11,font="A",color=NAVY,right=False):
        c.setFillColor(color)
        c.setFont(font,size)
        (c.drawRightString if right else c.drawString)(x,y,s)
    c.setFillColor(NAVY)
    c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor("#56d7c8")
    c.rect(X,H-92,46,4,fill=1,stroke=0)
    put(X,H-125,"ROSSMANN    /    SATIŞ ANALİTİĞİ",12,"B","#a9c9fe")
    for i,s in enumerate(["MySQL ve Makine","Öğrenmesi ile Satış","Tahminleme ve","Analiz Sistemi"]):
        put(X,612-52*i,s,39,"B","#ffffff")
    for y,line in zip([303,250,197],lines[2:7:2]):
        label,value=line.split("—",1)
        put(X,y,label.strip(),12,"A","#a9c9fe")
        put(184,y,value.strip(),14,"B","#ffffff")
        c.setStrokeColor("#324d72")
        c.line(X,y-15,W-X,y-15)
    put(X,70,lines[8],11,"B","#a9c9fe")
    y=0
    def new():
        nonlocal y
        c.showPage()
        put(X,H-40,"ROSSMANN     /     SATIŞ TAHMİNLEME",9,"B",BLUE)
        put(W-X,H-40,"MySQL    ×    scikit-learn",9,"A",INK,True)
        c.setStrokeColor("#d8e1ee")
        c.line(X,H-52,W-X,H-52)
        c.line(X,49,W-X,49)
        put(X,33,"Veritabanı ve Makine Öğrenmesi Entegrasyonu",8,"A",INK)
        put(W-X,33,f"{c.getPageNumber():02}",9,"B",BLUE,True)
        y=H-80
    def space(n):
        if y-n<54:
            new()
    code=False
    header=True
    new()
    for line in lines[11:]:
        if not line or line.startswith("<!--"):
            if not header:
                y-=11
            header=True
            continue
        if line.startswith("```"):
            code=not code
            y-=7
            continue
        if line.startswith("#"):
            if line.startswith(BREAKS) and y<H-95:
                new()
            space(72)
            title=line.lstrip("# ")
            c.bookmarkPage(title)
            c.addOutlineEntry(title,title)
            put(X,y,title,17 if line.startswith("## ") else 14,"B",BLUE)
            y-=26
        elif line.startswith("!["):
            label,rel=re.match(r"!\[(.*?)\]\((.*?)\)",line).groups()
            picture=ImageReader(str(DOC/rel))
            w,h=picture.getSize()
            limits = {"architecture.png":213, "dataflow.png":210, "erd.png":278}
            limit = limits.get(Path(rel).name,305 if "screenshots" in rel else 340)
            ratio=min(WIDTH/w, limit/h)
            height=h*ratio
            space(height+23)
            c.drawImage(picture,(W-w*ratio)/2,y-height+8,width=w*ratio,height=height)
            y-=height+5
            put(X,y,label,8.7,"A",INK)
            y-=19
        elif line.startswith("|"):
            if re.match(r"^\|\s*---",line):
                continue
            cells=[s.strip() for s in line.strip("|").split("|")]
            widths=[v*WIDTH for v in WIDTHS[len(cells)]]
            font="B" if header else "A"
            size=8 if len(cells)>=9 else 9
            wraps=[simpleSplit(s,font,size,w-8) for s,w in zip(cells,widths)]
            height=max(map(len,wraps))*11+7
            space(height)
            x=X
            for group,w in zip(wraps,widths):
                c.setFillColor("#254677" if header else "#edf3fa")
                c.rect(x,y-height+9,w-1,height-1,fill=1,stroke=0)
                for j,t in enumerate(group):
                    scale=min(size,size*(w-8)/max(1,pdfmetrics.stringWidth(t,font,size)))
                    put(x+4,y-4-11*j,t,scale,font,"#ffffff" if header else NAVY)
                x+=w
            y-=height
            header=False
        else:
            font,size,lead=("M",8.2,10.7) if code else ("A",10.6,14.9)
            parts=simpleSplit(line,font,size,WIDTH-4)
            space(lead*len(parts)+8)
            for part in parts:
                scale=min(size,size*(WIDTH-2)/max(1,pdfmetrics.stringWidth(part,font,size)))
                put(X,y,part,scale,font,INK if code else NAVY)
                y-=lead
            if not code:
                y-=10
    c.save()
    text=" ".join(p.extract_text() for p in PdfReader(pdf).pages)
    assert all(ch in text for ch in "çğıİöşü") and "[SONUÇ]" not in text and "[...]" not in text
    out=Path("tmp/pdfs")
    out.mkdir(exist_ok=True,parents=True)
    with pypdfium2.PdfDocument(str(pdf)) as document:
        for i,page in enumerate(document,1):
            page.render(scale=1.25).to_pil().save(out/f"p{i:02}.png")
        print("PDF",len(document),"sayfa")
