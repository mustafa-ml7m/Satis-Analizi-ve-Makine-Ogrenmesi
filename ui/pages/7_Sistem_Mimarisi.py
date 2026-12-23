from pathlib import Path

import streamlit as st

from ui.api_client import get
from ui.components import cards, section_header

d = get("/health")
cards(("API",d["api"]),("MySQL",d["db"]),("Aktif sürüm",d["run_id"] or "—"),
      ("Yüklü sürüm",d["loaded_run_id"] or "—",d["model_status"]))
section_header("Bileşenler","Tek makine · Docker Compose · HTTP / JSON ve MySQL protokolü")
image = Path(__file__).resolve().parents[2]/"docs/architecture/architecture.png"
if image.exists():
    st.image(str(image),use_container_width=True)
a,b = st.columns(2)
with a:
    section_header("Veri akışı")
    st.markdown("""
1. CSV dosyaları ilk yüklemede MySQL'e aktarılır.
2. Eğitim, geçmiş satışları SQL ile okur. Doğrulama en düşük ortalama RMSPE değerini seçer.
3. Test, tahmin ve deney kayıtları MySQL'e yazılır.
4. FastAPI aktif model sürümünü kontrol eder ve paylaşılan klasörden yükler.
5. Panel verileri API üzerinden okur. Senaryo sonuçları MySQL'de saklanır.
""")
with b:
    section_header("Tablo satır sayıları")
    st.dataframe([{"Tablo":k,"Satır":v} for k,v in d["table_counts"].items()],
                 hide_index=True,use_container_width=True)
