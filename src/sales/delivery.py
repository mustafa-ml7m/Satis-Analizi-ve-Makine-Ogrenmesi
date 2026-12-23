import re
import shutil
import subprocess
from pathlib import Path


def smoke(engine,url):
    import requests
    from sqlalchemy import text

    url = url.rstrip("/")
    r = requests.get(url+"/health",timeout=90)
    r.raise_for_status()
    data = r.json()
    if not data["run_id"] or data["run_id"]!=data["loaded_run_id"] or data["model_status"]!="ready":
        raise RuntimeError("API aktif modeli yüklemedi.")
    print("loaded_run_id =",data["loaded_run_id"])
    response = requests.post(url+"/scenarios",timeout=90,json=dict(
        store_id=1,start_date="2015-08-01",horizon_days=7,promo_policy="plan"))
    response.raise_for_status()
    result = response.json()
    with engine.connect() as c:
        n = c.scalar(text("""SELECT COUNT(*) FROM scenario_forecasts
                     WHERE scenario_id=:id AND run_id=:rid AND JSON_LENGTH(result_payload,'$.days')=7"""),
                     dict(id=result["scenario_id"],rid=data["run_id"]))
    if n!=1:
        raise RuntimeError("Senaryo kaydı bulunamadı.")
    print("scenario_forecasts: 1 kayıt doğrulandı")


def check():
    docs = Path("docs")
    md = docs/"report/RAPOR.md"
    pdf = md.with_suffix(".pdf")
    report = md.read_text(encoding="utf8") if md.exists() else ""
    readme = Path("README.md").read_text(encoding="utf8")
    ignore = Path(".gitignore").read_text().splitlines()
    safe = all(x in ignore for x in [".env","*.csv","*.joblib"])
    git = shutil.which("git")
    if Path(".git").exists():
        safe = safe and bool(git) and not subprocess.check_output(
            [git,"ls-files","--",".env","*.csv","*.joblib"])
    shots = docs/"screenshots"
    checks = {
        "Rapor MD":bool(report),
        "Güncel PDF":pdf.is_file() and md.is_file() and pdf.stat().st_mtime>md.stat().st_mtime,
        "Ölçüm sonuçları":bool(report) and "[SONUÇ]" not in report,
        "Diyagramlar":all((docs/f"architecture/{k}.{ext}").is_file()
            for k in ["architecture","erd","dataflow"] for ext in ["mmd","png"]),
        "Ekran görüntüleri":all((shots/f"{s}.png").is_file() for s in
            ["01","02","03","04","05","06","07","swagger","mysql"]),
        "Medium ve demo":all((docs/f).is_file() for f in ["medium/medium_article.md","demo/demo_script.md"]),
        "Gizli dosya kuralları":safe,
    }
    for label,ok in checks.items():
        print("✅" if ok else "❌",label)
    if "[...]" in report or re.search(r"^Ders adı —[ \t]*$",report,flags=re.MULTILINE):
        print("⚠ Kapakta ders adı veya öğrenci bilgileri eksik.")
    for label in ("GitHub","Video","Medium"):
        if not re.search(r"\["+label+r"\]\(https?://",readme):
            print(f"⚠ {label} bağlantısı bekleniyor.")
    if not all(checks.values()):
        raise SystemExit(1)
