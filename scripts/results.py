"""Turn the current MySQL snapshot into the report and the article."""
import json
import re
from pathlib import Path

DOC = Path("docs/report")
ART = Path("docs/medium/medium_article.md")
NAMES = {"seasonal_naive":"Referans","ridge":"Ridge","hist_gradient_boosting":"HGB"}
SOURCES = {"relational":"İlişkisel","json":"JSON","json_indexed":"İndeksli JSON"}
EXPS = {
    "ingest_time":"İlk yükleme", "full_fetch":"Tam okuma",
    "store_range_fetch":"Mağaza aralığı","monthly_aggregate":"Aylık toplam",
    "preprocess":"Ön işleme",
}


def num(x, k=2):
    return f"{float(x):,.{k}f}".translate(str.maketrans(",.",".,"))


def pct(x):
    return "%"+num(float(x)*100)


def table(header, rows):
    return "\n".join("| "+" | ".join(str(v) for v in row)+" |" for row in
                     [header, ["---"]*len(header), *rows])


def put(path, sections):
    s = path.read_text(encoding="utf8")
    for k, val in sections.items():
        start, end = f"<!-- {k} -->",f"<!-- /{k} -->"
        if s.count(start)!=1 or s.count(end)!=1:
            raise ValueError(f"Bölüm bulunamadı {k}")
        s = s.split(start)[0]+start+"\n"+val+"\n"+end+s.split(end)[1]
    if "[SONUÇ]" in s:
        raise ValueError("Tamamlanmamış bölüm.")
    path.write_text(s,encoding="utf8")


def read_results(root):
    d = json.loads((root/"measurements.json").read_text(encoding="utf8"))
    coverage = json.loads((root/"coverage.json").read_text(encoding="utf8"))
    log = (root/"islem.log").read_text(encoding="utf8",errors="replace")
    groups = [int(n) for n in re.findall(r"(\d+) passed,",log)]
    active, = [m for m in d["models"] if m["is_active"]]
    health = d["health"]
    f = d["forecast"]
    if not (len(groups)==3 and "All checks passed!" in log and
            "Tüm aşamalar tamamlandı." in log and "scenario_forecasts: 1 kayıt doğrulandı" in log
            and coverage["totals"]["percent_covered"]>=70 and len(d["benchmark"])==17
            and len(d["cv"])==24 and len(d["backtest"])==48 and health["model_status"]=="ready"
            and health["loaded_run_id"]==health["run_id"]==active["run_id"]
            and (f["n"], f["stores"], f["days"], int(f["invalid"]))==(41088,856,48,0)):
        raise ValueError("Aktif model, deney, tahmin veya test kanıtları eksik.")
    return d, active, groups, coverage["totals"]


def compose(root):
    d,m,groups,cov = read_results(root)
    b = {(r["experiment"],r["storage_type"]):r for r in d["benchmark"]}
    rel,js,idx = SOURCES
    models = d["models"]
    ref = next(r for r in models if r["algorithm"]=="seasonal_naive" and r["data_source"]==rel)
    twin = next(r for r in reversed(models) if r["algorithm"]==m["algorithm"] and r["data_source"]==js)
    def median(e,s):
        return b[e,s]["median_ms"]
    def mb(s):
        return b["storage_size_mb",s]["extra"]["mb"]
    name = NAMES[m["algorithm"]]
    hit = "karşıladı" if m["target_met"] else "karşılayamadı"
    metric = (f'{name} modeli, üç doğrulama döneminde ortalama {pct(m["cv_rmspe_mean"])} RMSPE ile '
              f'seçildi. Ayrılmış testte RMSPE {pct(m["rmspe"])}, referansta {pct(ref["rmspe"])} oldu. '
              f'Model, %{num(m["baseline_improvement_pct"],3)} göreli iyileşmeyle %10 hedefini {hit}. '
              f'Tahmin aralığının testteki kapsama oranı {pct(m["interval_coverage_test"])} oldu.')
    read = (f'Tam veri okumasının medyan süresi ilişkisel görünümde {num(median("full_fetch",rel)/1000)} sn, '
            f'JSON yolunda {num(median("full_fetch",js)/1000)} sn oldu. '
            f'Veri ve indeksler sırasıyla {num(mb(rel))} ve {num(mb(js))} MiB yer kapladı.')
    diff = abs(float(twin["rmspe"])-float(m["rmspe"]))
    eq = (f'Aynı ayarların iki kaynaktaki test RMSPE farkı {num(diff,5)}, '
          f'MAE farkı {num(abs(float(twin["mae"])-float(m["mae"])),3)} € olarak ölçüldü.')
    rng = "store_range_fetch"
    lookup = (f'Mağaza 1 için Ocak–Mart 2015 aralığında JSON sorgusunun medyan süresi '
              f'indeks öncesi {num(median(rng,js),3)} ms, indeks sonrası {num(median(rng,idx),3)} ms oldu. '
              f'İndeksli JSON toplam {num(mb(idx))} MiB yer kapladı. ')
    plans = []
    for src in SOURCES:
        plan = b[rng,src]["extra"]["explain"][0]
        plans.append(f'{SOURCES[src]} → {plan["type"]} ({plan["key"] or "indeks yok"})')
    k = d["comparison"]
    f = d["forecast"]
    forecast = (f'1 Ağustos–17 Eylül 2015 için {f["stores"]} mağazada {num(f["n"],0)} günlük kayıt '
                f'üretildi. {num(f["closed"],0)} kapalı günde satış ve sınırlar sıfırdır. '
                f'Toplam satış tahmini {num(f["total"])} € oldu. '
                f'Her üç 48 günlük dönemde de verisi bulunan {k["n_stores_compared"]} mağazanın '
                f'tahmini {num(k["matched_total"])} €, 364 gün önceki satışı {num(k["prior_total"])} €, '
                f'önceki 48 gündeki satışı {num(k["recent_total"])} € oldu. '
                f'{k["excluded_stores"]} mağaza karşılaştırmanın dışında kaldı.')
    score = table(["Model","CV","RMSPE","MAE €","RMSE €","MAPE","WAPE","R²","Kapsama"],[
        [NAMES[r["algorithm"]]+(" JSON" if r["data_source"]==js else ""),
         pct(r["cv_rmspe_mean"]),pct(r["rmspe"]),num(r["mae"]),num(r["rmse"]),
         pct(r["mape"]),pct(r["wape"]),num(r["r2"],3),pct(r["interval_coverage_test"])] for r in models])
    levels = {r["fallback_level"]:r["n"] for r in d["fallback"]}
    fallback = ", ".join(f'{i}. seviye {num(levels.get(i,0),0)}' for i in range(1,6))
    timed = table(["İşlem","Kaynak","n","Ort. ms","Medyan ms","SS ms"],[
        [label,SOURCES[s],r["n"],num(r["mean_ms"],3),num(r["median_ms"],3),
         num(r["std_ms"],3) if r["n"]>1 else "—"]
        for e,label in EXPS.items() for s in SOURCES if (r:=b.get((e,s)))])
    args = m["hyperparams"]
    params = json.loads(args) if isinstance(args,str) else args
    params = ", ".join(f"{key}={v}" for key,v in params.items()) or "son sekiz hafta"
    limit = "sağlandı" if float(m["rmspe"])<=.20 else "aşıldı"
    more = ""
    if float(m["interval_coverage_test"])<.70:
        more += " Düşük kapsama, doğrulama hatalarının yaz dönemindeki belirsizliği eksik temsil ettiğini düşündürüyor."
    if not m["target_met"]:
        more += " Gecikmeli satışların eksikliği ve dönemsel değişimler olası etkenlerdir. Teste göre ayar değiştirilmedi."
    tests = (f'MySQL {d["database"]["version"]} üzerinde Ruff başarılı oldu. Pytest ile '
             f'{groups[0]} birim ve API testi, {sum(groups[1:])} entegrasyon testi geçti. '
             f'Toplam {sum(groups)} testte satış paketi ve API için satır kapsamı '
             f'%{num(cov["percent_covered"])} ({cov["covered_lines"]}/{cov["num_statements"]}) oldu. '
             'İki veri kaynağı filtreli ve filtresiz karşılaştırıldı. Aktif modelin API tarafından '
             'yüklenmesi ve senaryo kimliğinin MySQL içinde bulunması ayrıca doğrulandı.')
    put(DOC/"RAPOR.md",{
        "ozet":metric+" "+read,
        "metrik":"\n\n".join([
            "### Test sonuçları ve tahminler",
            f'Sürüm {m["run_id"]} için seçim ayarları {params}. Eğitimde {num(m["n_train"],0)}, '
            f'testte {num(m["n_test"],0)} açık ve pozitif satışlı mağaza-gün kullanıldı.',
            score,
            "CV sütunu üç doğrulamanın ortalama RMSPE değeridir. Son satırda seçilen ayar JSON verisiyle yeniden sınandı. "
            "MAE ve RMSE satış birimindedir. RMSPE büyük oransal hatalara daha yüksek ağırlık verir. "
            "MAPE mutlak yüzde hatalarının ortalaması, WAPE mutlak hataların toplam satışa oranıdır.",
            metric+f" Ek RMSPE sınırı (%20) {limit}."+more,
            f"Referans modelde kullanılan kural düzeylerine göre gözlem sayıları {fallback}.",
            "![Günlük gerçekleşen satış ve tahmin](backtest.png)",
            "### Özellikler ve ileri tarih planı",
            "![Model girdilerinin önem sıralaması](importance.png)",
            "En yüksek önem puanını, her mağaza için haftanın aynı gününde hesaplanan geçmiş log satış ortalaması aldı. "
            "Promosyon ikinci sıradaydı. Sütunların karıştırılmasıyla elde edilen değerler bir satış artışı oranı değildir.",
            forecast,
            "Kaggle planında gerçekleşen satış yer almaz. Test hatası, 14 Haziran–31 Temmuz 2015 dönemine aittir. "
            "Senaryoların promosyon farkı aynı gün ve mağazada iki farklı model tahmininin farkıdır."]),
        "deney":"\n\n".join([timed,read+" "+eq,
            "İlk yükleme tek ölçümdür. İlişkisel süre günlük satışları yazmayı, JSON süresi bu satırlardan "
            "doküman üretip yazmayı kapsar. Bu iki işlem aynı işi yapmadığı için süreleri salt yazma hızı olarak yorumlamadım.",
            "### İndeksin etkisi",
            lookup+"EXPLAIN çıktısında mağaza sorgusunun erişim yolları " + ", ".join(plans)+". "
            "Bu çalıştırmada MySQL'in indeks öncesi ve sonrası bildirdiği toplam boyut aynıydı. "
            "Bu ölçümden ek indeksin alan maliyetini ayıramıyoruz.",
            "![Okuma ve işlem sürelerinin medyanı](benchmark.png)",
            "Aynı mağaza ve tarih filtresi için kullanılan üç erişim yolu aşağıdaki sorgularla incelenebilir.",
            "```sql\nEXPLAIN SELECT sales FROM daily_sales WHERE store_id=1\n"
            "AND sales_date BETWEEN '2015-01-01' AND '2015-03-31';\n"
            "EXPLAIN SELECT doc->>'$.metrics.sales' FROM sales_docs\n"
            "WHERE CAST(doc->>'$.store.id' AS UNSIGNED)=1\n"
            "AND doc->>'$.date' BETWEEN '2015-01-01' AND '2015-03-31';\n"
            "EXPLAIN SELECT doc->>'$.metrics.sales' FROM sales_docs WHERE g_store_id=1\n"
            "AND g_sales_date BETWEEN '2015-01-01' AND '2015-03-31';\n```",
            "İndeks mağaza ve tarih aralığını daraltır. Aylık toplamada tüm mağazalar ve tarihler "
            "okunduğundan aynı hızlanma görülmez. Tam okuma süreleri ise birbirine yakındır."]),
        "test":tests,
        "sonuc":f'{name} için açık mağaza-gün başına ortalama mutlak hata {num(m["mae"])} € oldu. '
            'İlişkisel yapı, mağaza bilgilerinin tek yerde güncellenmesi ve anahtar bütünlüğü açısından uygundur. '
            'JSON belgeleri tek kayıtta ayrıntı sunarken mağaza bilgilerini tekrarlar. İndeksin yararı sorgu türüne bağlıdır. '
            'İki kaynakta verinin eşleşmesi, işlem süresi ile tahmin kalitesini ayrı değerlendirmeyi sağladı.'
    })
    put(ART,{"metin":"\n\n".join([metric,"![Gerçek satış ve tahmin](../report/backtest.png)",
        forecast,read+" "+eq,lookup,
        "Sorgu planında "+", ".join(plans)+". Bu ölçümler tek makineye ve bu veri kümesine özgü. "
        "Bir mağazaya ait günleri aramakla bütün satışları toplamak farklı sorgular. İndeks kararını en sık kullanılan sorguya göre vermek gerekiyor.",
        "![Veri yapıları ve süreler](../report/benchmark.png)"])})
    return d,m
