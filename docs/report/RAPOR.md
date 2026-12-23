# MySQL ve Makine Öğrenmesi ile Satış Tahminleme ve Analiz Sistemi

Ders adı — 

Ad soyad — Mustafa Almelhem

Öğrenci numarası — 240404936

Teknik rapor · 16 Aralık 2026

\newpage

## 1. Özet

Bu çalışma, günlük mağaza satışlarını tahmin etmek ve satış verisinin saklanma biçiminin işlem maliyetine etkisini incelemek için tasarlandı. Rossmann'ın geçmiş satışları ve gelecek planı ilk yükleme sırasında MySQL 8.0'a aktarılır. İlişkisel görünüm ile JSON dokümanlarından gelen veriler aynı anahtarlar ve içerik üzerinden karşılaştırılır. Model adayları zaman sıralı üç doğrulama döneminde değerlendirilir. Ayrılmış testin amacı seçilmiş ayarların yeni tarihlerdeki hatasını ölçmektir. Model sonuçları ve senaryo kayıtları aynı veritabanına geri yazılır. Kullanıcı FastAPI üzerinden çalışan Streamlit panelinde tahminleri inceler.

<!-- ozet -->
HGB modeli, üç doğrulama döneminde ortalama %15,50 RMSPE ile seçildi. Ayrılmış testte RMSPE %13,50, referansta %14,11 oldu. Model, %4,345 göreli iyileşmeyle %10 hedefini karşılayamadı. Tahmin aralığının testteki kapsama oranı %81,18 oldu. Tam veri okumasının medyan süresi ilişkisel görünümde 12,10 sn, JSON yolunda 11,92 sn oldu. Veri ve indeksler sırasıyla 68,89 ve 383,97 MiB yer kapladı.
<!-- /ozet -->

## 2. Giriş

Stok siparişi, personel vardiyaları ve kampanya takvimi, günlük satış tahminlerini farklı biçimlerde kullanır. Kapalı bir mağaza için yüksek satış öngörmek fazla siparişe, yoğun bir günü düşük tahmin etmek eksik personele yol açabilir. Bu nedenle ileri plan bilgisi ile geçmiş satışların ayrılması gerekir [3], [6].

MySQL, işlem bütünlüğü, ilişkisel kısıtları, analitik sorguları ve yerleşik JSON desteği sayesinde sipariş, envanter ve mağaza yönetimi gibi uygulamalara uygundur [1]. Araştırma sorusu aynı gözlemlerin ilişkisel tablolarda veya iç içe JSON belgelerinde tutulmasının depolamayı, veri hazırlama süresini, sorgu maliyetini ve tahmin hatasını nasıl etkilediğidir.

## 3. Sistem mimarisi

![Tek makinedeki bileşenler](../architecture/architecture.png)

Tarayıcı, Streamlit ile HTTP ve WebSocket üzerinden etkileşir. Streamlit yalnızca FastAPI'ye HTTP/JSON çağrısı yapar. API ve Python işlem hattı MySQL protokolüyle 3306 portuna bağlanır [8]–[11]. Docker Compose servisleri tek makinede çalışacak şekilde yapılandırılmıştır. Ayrı bir önbellek servisi yoktur. Streamlit'in süreç içi st.cache_data belleği geçmiş satış, mağaza ve deney GET yanıtlarını 60 saniye saklar. Aktif model, tahmin, senaryo ve sağlık çağrıları her seferinde yenilenir.

![Verinin iki yönlü akışı](../architecture/dataflow.png)

İşlem hattı paylaşılan klasöre geçici bir model yazar, atomik ad değişimi yapar ve aktif sürümü transaction içinde değiştirir. API başlangıçta, sağlık ve senaryo isteklerinde sürümü denetler. Yeni dosya yüklenemiyorsa son çalışan modeli korur ve stale durumunu bildirir. API'nin modele salt okunur erişimi vardır. CSV dizinine yalnız işlem hattı erişir.

## 4. Veritabanı tasarımı

![İlişkiler ve bağımsız deney tabloları](../architecture/erd.png)

InnoDB tabloları utf8mb4 kullanır. Bölünmüş mağaza ve kod tabloları tekrarları azaltır. Boyut tablosunda bir mağazanın tek kaydı bulunur. Merkezdeki günlük olgu çevresinde mağaza, takvim ve tatil boyutları yer alır. Bu yıldız benzeri yapı mağaza özelliklerini güncellerken tutarsızlık riskini azaltır [7]. Ayrıntılı DDL db/init altındaki altı SQL dosyasındadır.

| Tablo grubu | Anahtarlar ve içerik |
|---|---|
| store_types, assortment_types, holiday_types, promo_intervals | TINYINT kimlik, benzersiz kod veya ay etiketi |
| stores, calendar | SMALLINT mağaza ve DATE gün anahtarı. Mesafe INT, açılışlar DATE, bayraklar BOOLEAN |
| daily_sales | Mağaza ve gün birlikte birincil anahtar. Satış ve müşteri sayısı işaretsiz INT |
| planned_store_days | Mağaza ve plan tarihi, benzersiz INT plan kimliği, açık ve kampanya bilgisi |
| sales_docs | BIGINT kimlik, JSON gövde, üretilmiş mağaza ve tarih alanları |
| model_runs, cv_results | Sürüm ve grup kimlikleri, JSON ayarlar, tarih sınırları, DECIMAL hatalar |
| backtest_predictions, forecasts | Sürüm ve mağaza-gün dış anahtarları, DECIMAL tahminler ve sınırlar |
| feature_importances, scenario_forecasts | Önem sırası, senaryo girdi ve çıktı JSON belgeleri |
| benchmark_results | Deney, kaynak, tekrar, DECIMAL süre ve JSON sorgu planı |

Mağaza ve tarih anahtarının sırası aynı mağazanın ardışık günlerini birlikte okumayı kolaylaştırır. Ayrı tarih indeksi zincir toplamlarını destekler. Segment, aktif sürüm, tahmin tarihi ve geçmiş test indeksleri sık kullanılan filtrelerle uyumludur. JSON tasarımında store, metrics ve flags alanları tek belgede yer alır. Mağaza özellikleri her gün tekrar eder. Üretilmiş iki sütunun bileşik indeksi ancak indekssiz deneyden sonra eklenir [1].

### 4.1. Verinin saklanması ve çekilmesi

src/sales/ingest.py, dosyaları ilk yüklemede temizler ve SQLAlchemy üzerinden toplu INSERT uygular. Günlük JSON kayıtları temizlenmiş tablolardan INSERT INTO sales_docs SELECT JSON_OBJECT işlemiyle oluşturulur. Promo2 aralığı isteğe bağlıdır. LEFT JOIN bu bilgisi olmayan mağazaları korur.

```sql
CREATE VIEW v_sales_features AS
SELECT f.store_id, f.sales_date AS sales_date, f.sales, f.is_open, f.promo,
 h.code AS holiday_type, f.school_holiday, t.code AS store_type, a.code AS assortment,
 s.competition_distance_m, s.competition_open_date, s.has_promo2, s.promo2_start_date,
 p.months_label AS promo_interval, c.year,c.quarter,c.month,c.day,c.week_of_year,c.day_of_week,c.is_weekend
FROM daily_sales f
INNER JOIN stores s ON s.store_id=f.store_id
INNER JOIN store_types t ON t.store_type_id=s.store_type_id
INNER JOIN assortment_types a ON a.assortment_id=s.assortment_id
INNER JOIN calendar c ON c.date_key=f.sales_date
INNER JOIN holiday_types h ON h.holiday_type_id=f.holiday_type_id
LEFT JOIN promo_intervals p ON p.promo_interval_id=s.promo_interval_id;
SELECT * FROM v_sales_features
WHERE is_open=1 AND sales>0 AND sales_date<=:end;
```

src/sales/loaders.py ikinci yolu JSON_TABLE ile düzleştirir. Aşağıdaki kısaltılmış sorgu belge yolunu gösterir. Gerçek sorgu tatil ve mağaza özelliklerini de içerir.

```sql
SELECT j.* FROM sales_docs d
JOIN JSON_TABLE(d.doc, '$' COLUMNS (
  store_id INT PATH '$.store.id',
  sales_date DATE PATH '$.date',
  sales INT PATH '$.metrics.sales',
  promo_interval VARCHAR(20)
    PATH '$.store.promo2.interval' NULL ON EMPTY
)) AS j ON TRUE;
```

Her iki yol 200.000 satırlık parçalarla okunur. SKU ya da ürün bilgisi kullanılmaz. Anahtarlar doğrudan daily_sales alt kümesi ile denetlenir.

Model ve tahmin kayıtları aşağıdaki sorgularla incelenebilir.

```sql
SELECT algorithm, data_source, rmspe, mae, rmse, mape, wape,
       r2, baseline_improvement_pct, interval_coverage_test
FROM model_runs ORDER BY run_id;
SELECT * FROM v_active_forecasts WHERE store_id=1;
```

src/sales/repository.py ve forecast.py yazma işlemlerini, api/routers ve ui/pages sonuç gösterimini üstlenir. Senaryoda API sonucu veritabanına ekler ve kimliğiyle geri okur. Geçen yıl ve son 48 gün kıyasları her iki dönemde de eksiksiz ortak mağazaları kullanır.

### 4.2. Ön işleme ve algoritmalar

MySQL yüklemesinde geçmişte 1.017.209 satış satırı ve 1.115 mağaza, planda 41.088 satır ve 856 mağaza bulundu. Planın 11 eksik açık bilgisi 1 kabul edildi. Eksik üç rakip mesafesi yüklemede NULL kalır ve eğitim medyanıyla doldurulur. 2014 ikinci yarısında kaydı olmayan 180 mağaza için yapay satış eklenmez. Eğitim ve hata hesabı yalnız açık, pozitif satışlı günleri kullanır. Gelecekte bilinmeyen müşteri sayısı dışarıda tutulur.

src/sales/features.py takvim, rakip ve promosyon sürelerini üretir. Eylül etiketi Sept olarak işlenir. Mağaza ve mağaza-gün log satış ortalamaları, promosyon oranı ve geçmiş uzunluğu yalnız önceki açık günlerden türetilir. İlk 28 gözlemde bu özetler eksiktir. Sonraki dönem boyunca geçmiş eğitim sonundaki haliyle sabitlenir.

Referans, son sekiz haftada aynı mağaza, gün ve promosyon için en az iki gözlemin medyanını kullanır. Bu mümkün değilse sırasıyla mağaza ve gün, tüm geçmişte mağaza ve promosyon, son sekiz haftada mağaza tipi, gün ve promosyon, son olarak genel medyan kullanılır. Uygulama src/sales/baseline.py içindedir.

Ridge için 0,1, 1 ve 10 ceza katsayıları denenir. Sayılar medyan, eksik göstergesi ve standartlaştırma ile hazırlanır. Kategoriler tek sıcak kodlanır. Histogram tabanlı gradyan artırma, promosyon ve gün gibi değişkenlerin doğrusal olmayan etkileşimlerini öğrenebilir [2], [4], [5]. Ağaç sayısı 400 iterasyonla sınırlandırılır, öğrenme oranları 0,05 ve 0,1, yaprak sayıları 31 ve 63'tür. L2 cezası 1, rastgelelik tohumu 42 ve erken durdurma kapalıdır. Logaritmik hedef log1p ile kurulur ve expm1 ile avroya çevrilir.

### 4.3. Eğitim, test ve gösterim

| Pencere | Başlangıç | Bitiş | Geçmiş sonu |
|---|---|---|---|
| Doğrulama 1 | 21.01.2015 | 09.03.2015 | 20.01.2015 |
| Doğrulama 2 | 10.03.2015 | 26.04.2015 | 09.03.2015 |
| Doğrulama 3 | 27.04.2015 | 13.06.2015 | 26.04.2015 |
| Ayrılmış test | 14.06.2015 | 31.07.2015 | 13.06.2015 |
| Gelecek | 01.08.2015 | 17.09.2015 | 31.07.2015 |

src/sales/train.py her 48 günlük pencerede aynı tarihli mağazaları birlikte tutar. Adaylar üç doğrulama RMSPE değerinin ortalaması, eşitlikte standart sapması ile sıralanır. Her algoritmanın seçilen ayarı testte bir kez değerlendirilir. Gelecek tahmininde kazanan ayar tüm geçmişle yeniden eğitilir. Test skoru bu son eğitimin ölçümü değildir.

Log ölçekte gerçek ile tahmin farkının doğrulama dönemlerindeki yüzde 10 ve 90 kantilleri yaklaşık %80 aralık için kullanılır. Test kapsaması ayrıca ölçülür. Kapalı gün tahmini ve sınırları sıfırdır. Plan dışındaki günlerde geçmişte aynı günün açık olma oranı %50'yi aşarsa mağaza açık kabul edilir. Tatil olmadığı ve plan politikası için promosyon yapılmadığı varsayılır.

<!-- metrik -->
### Test sonuçları ve tahminler

Sürüm 3 için seçim ayarları max_iter=400, random_state=42, learning_rate=0.1, early_stopping=False, max_leaf_nodes=31, l2_regularization=1.0. Eğitimde 798.454, testte 45.884 açık ve pozitif satışlı mağaza-gün kullanıldı.

| Model | CV | RMSPE | MAE € | RMSE € | MAPE | WAPE | R² | Kapsama |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Referans | %22,44 | %14,11 | 714,25 | 1.035,59 | %10,42 | %10,00 | 0,888 | %91,52 |
| Ridge | %18,02 | %16,00 | 808,19 | 1.150,06 | %11,89 | %11,31 | 0,862 | %79,01 |
| HGB | %15,50 | %13,50 | 681,39 | 986,41 | %9,85 | %9,54 | 0,898 | %81,18 |
| HGB JSON | %15,50 | %13,50 | 681,39 | 986,41 | %9,85 | %9,54 | 0,898 | %81,18 |

CV sütunu üç doğrulamanın ortalama RMSPE değeridir. Son satırda seçilen ayar JSON verisiyle yeniden sınandı. MAE ve RMSE satış birimindedir. RMSPE büyük oransal hatalara daha yüksek ağırlık verir. MAPE mutlak yüzde hatalarının ortalaması, WAPE mutlak hataların toplam satışa oranıdır.

HGB modeli, üç doğrulama döneminde ortalama %15,50 RMSPE ile seçildi. Ayrılmış testte RMSPE %13,50, referansta %14,11 oldu. Model, %4,345 göreli iyileşmeyle %10 hedefini karşılayamadı. Tahmin aralığının testteki kapsama oranı %81,18 oldu. Ek RMSPE sınırı (%20) sağlandı. Gecikmeli satışların eksikliği ve dönemsel değişimler olası etkenlerdir. Teste göre ayar değiştirilmedi.

Referans modelde kullanılan kural düzeylerine göre gözlem sayıları 1. seviye 45.884, 2. seviye 0, 3. seviye 0, 4. seviye 0, 5. seviye 0.

![Günlük gerçekleşen satış ve tahmin](backtest.png)

### Özellikler ve ileri tarih planı

![Model girdilerinin önem sıralaması](importance.png)

En yüksek önem puanını, her mağaza için haftanın aynı gününde hesaplanan geçmiş log satış ortalaması aldı. Promosyon ikinci sıradaydı. Sütunların karıştırılmasıyla elde edilen değerler bir satış artışı oranı değildir.

1 Ağustos–17 Eylül 2015 için 856 mağazada 41.088 günlük kayıt üretildi. 5.984 kapalı günde satış ve sınırlar sıfırdır. Toplam satış tahmini 241.253.966,35 € oldu. Her üç 48 günlük dönemde de verisi bulunan 676 mağazanın tahmini 193.614.009,70 €, 364 gün önceki satışı 187.421.206,00 €, önceki 48 gündeki satışı 198.195.963,00 € oldu. 180 mağaza karşılaştırmanın dışında kaldı.

Kaggle planında gerçekleşen satış yer almaz. Test hatası, 14 Haziran–31 Temmuz 2015 dönemine aittir. Senaryoların promosyon farkı aynı gün ve mağazada iki farklı model tahmininin farkıdır.
<!-- /metrik -->

### 4.4. Veri yapısının etkisi

src/sales/benchmark.py tam okumada bir ısınma ve beş tekrar, mağaza aralığı ve aylık toplam sorgularında bir ısınma ve on tekrar uygular. Yükleme süresi tek yükleme sırasında kaydedilir. Alan, veri ve indeks baytlarının toplamından hesaplanır. EXPLAIN ile erişim türü ve kullanılan anahtar incelenir. Ölçümlerde aynı bilgisayar ve sorgu parametreleri kullanılır. Kaynak sıralaması sabittir. Disk ve bellek önbellekleri sıfırlanmadığı için süreler bu çalıştırmaya özgüdür.

<!-- deney -->
| İşlem | Kaynak | n | Ort. ms | Medyan ms | SS ms |
| --- | --- | --- | --- | --- | --- |
| İlk yükleme | İlişkisel | 1 | 27.110,309 | 27.110,309 | — |
| İlk yükleme | JSON | 1 | 48.385,229 | 48.385,229 | — |
| Tam okuma | İlişkisel | 5 | 12.204,592 | 12.102,552 | 615,036 |
| Tam okuma | JSON | 5 | 11.781,640 | 11.920,024 | 479,663 |
| Mağaza aralığı | İlişkisel | 10 | 1,429 | 1,345 | 0,246 |
| Mağaza aralığı | JSON | 10 | 394,005 | 392,818 | 9,290 |
| Mağaza aralığı | İndeksli JSON | 10 | 2,085 | 1,520 | 1,287 |
| Aylık toplam | İlişkisel | 10 | 330,310 | 329,765 | 6,375 |
| Aylık toplam | JSON | 10 | 2.197,760 | 2.201,164 | 26,644 |
| Aylık toplam | İndeksli JSON | 10 | 2.081,525 | 2.072,226 | 22,843 |
| Ön işleme | İlişkisel | 10 | 1.492,431 | 1.446,734 | 154,573 |
| Ön işleme | JSON | 10 | 1.556,563 | 1.541,289 | 128,177 |

Tam veri okumasının medyan süresi ilişkisel görünümde 12,10 sn, JSON yolunda 11,92 sn oldu. Veri ve indeksler sırasıyla 68,89 ve 383,97 MiB yer kapladı. Aynı ayarların iki kaynaktaki test RMSPE farkı 0,00000, MAE farkı 0,000 € olarak ölçüldü.

İlk yükleme tek ölçümdür. İlişkisel süre günlük satışları yazmayı, JSON süresi bu satırlardan doküman üretip yazmayı kapsar. Bu iki işlem aynı işi yapmadığı için süreleri salt yazma hızı olarak yorumlamadım.

### İndeksin etkisi

Mağaza 1 için Ocak–Mart 2015 aralığında JSON sorgusunun medyan süresi indeks öncesi 392,818 ms, indeks sonrası 1,520 ms oldu. İndeksli JSON toplam 383,97 MiB yer kapladı. EXPLAIN çıktısında mağaza sorgusunun erişim yolları İlişkisel → range (PRIMARY), JSON → ALL (indeks yok), İndeksli JSON → range (ix_docs_store_date). Bu çalıştırmada MySQL'in indeks öncesi ve sonrası bildirdiği toplam boyut aynıydı. Bu ölçümden ek indeksin alan maliyetini ayıramıyoruz.

![Okuma ve işlem sürelerinin medyanı](benchmark.png)

Aynı mağaza ve tarih filtresi için kullanılan üç erişim yolu aşağıdaki sorgularla incelenebilir.

```sql
EXPLAIN SELECT sales FROM daily_sales WHERE store_id=1
AND sales_date BETWEEN '2015-01-01' AND '2015-03-31';
EXPLAIN SELECT doc->>'$.metrics.sales' FROM sales_docs
WHERE CAST(doc->>'$.store.id' AS UNSIGNED)=1
AND doc->>'$.date' BETWEEN '2015-01-01' AND '2015-03-31';
EXPLAIN SELECT doc->>'$.metrics.sales' FROM sales_docs WHERE g_store_id=1
AND g_sales_date BETWEEN '2015-01-01' AND '2015-03-31';
```

İndeks mağaza ve tarih aralığını daraltır. Aylık toplamada tüm mağazalar ve tarihler okunduğundan aynı hızlanma görülmez. Tam okuma süreleri ise birbirine yakındır.
<!-- /deney -->

## 5. Uygulama ve kurulum

| Bileşen | Kullanılan sürüm |
|---|---|
| Docker Engine, Compose, MySQL | 29.10.2, 5.8.1, 8.0.46 |
| Python, pandas, NumPy | 3.11.18, 2.2.3, 1.26.4 |
| scikit-learn, SQLAlchemy, PyMySQL | 1.5.2, 2.0.41, 1.1.2 |
| FastAPI, Streamlit, Plotly | 0.115.14, 1.40.2, 5.24.1 |
| PyArrow | 17.0.0 (tablo gösterimi) |

CSV dosyaları data/raw/rossmann altında olmalıdır. Yeni kurulumda .env.example dosyasını .env olarak kopyalayın ve iki farklı parola atayın. Mevcut .env dosyasını koruyun. Proje kökünde servisleri, ardından işlem hattını çalıştırın.

```bash
docker compose up -d --build --wait db api ui
docker compose --profile pipeline build pipeline
docker compose --profile pipeline run --rm pipeline python -m sales.workflow
```

Windows ilk kurulumunda Baslat.cmd aynı sırayı otomatik yürütür. Sonraki açılışlarda docker compose up -d db api ui yeterlidir. Panel http://localhost:8501 ve API belgeleri http://localhost:8000/docs adreslerindedir. Workbench bağlantısında 127.0.0.1, 3306, sales_app ve sales_forecast kullanılır. Parola .env içindeki MYSQL_PASSWORD değeridir.

Yerel seçenekte yalnız MySQL servisini açıp Python 3.11 sanal ortamında requirements-dev.txt ile paketi kurun. python -m sales.cli all komutundan sonra API ve paneli ayrı terminallerde başlatın. README, yerel komutları, Workbench bağlantısını ve senaryo yazma kontrolünü içerir.

<!-- test -->
MySQL 8.0.46 üzerinde Ruff başarılı oldu. Pytest ile 23 birim ve API testi, 6 entegrasyon testi geçti. Toplam 29 testte satış paketi ve API için satır kapsamı %83,30 (943/1132) oldu. İki veri kaynağı filtreli ve filtresiz karşılaştırıldı. Aktif modelin API tarafından yüklenmesi ve senaryo kimliğinin MySQL içinde bulunması ayrıca doğrulandı.
<!-- /test -->

Panelin yedi sayfası gerçek verilerle sınandı. PyArrow uyumluluk düzeltmesinin ardından iki arayüz testi ile model ve canlı API testleri yeniden geçti. Yeniden başlatılan sistemde aktif model dosyasının SHA-256 özeti değişmedi.

## 6. Sonuç ve değerlendirme

<!-- sonuc -->
HGB için açık mağaza-gün başına ortalama mutlak hata 681,39 € oldu. İlişkisel yapı, mağaza bilgilerinin tek yerde güncellenmesi ve anahtar bütünlüğü açısından uygundur. JSON belgeleri tek kayıtta ayrıntı sunarken mağaza bilgilerini tekrarlar. İndeksin yararı sorgu türüne bağlıdır. İki kaynakta verinin eşleşmesi, işlem süresi ile tahmin kalitesini ayrı değerlendirmeyi sağladı.
<!-- /sonuc -->

Veri statiktir. Hava durumu, eyalet ve gecikmeli satış özellikleri eksiktir. Plan dışı varsayımlar ve tek düğüm ölçek sınırı dikkate alınmalıdır. Promosyon farkı model tahminidir ve nedensel etki göstermez. Sonraki adımlar gecikmeli ve kayan pencere özelliklerini sızıntı olmadan eklemek, yeniden eğitimi zamanlamak, veri değişimini izlemek ve replikasyonu değerlendirmektir. Tarih tabanlı RANGE bölümleme için InnoDB dış anahtar kısıtları ayrıca incelenmelidir. Analitik sorgu hacmi büyürse HeatWave gibi bir motor karşılaştırılabilir.

Yazının yayına hazırlanan sürümü docs/medium/medium_article.md dosyasındadır.

## 7. Kaynakça

[1] Oracle, MySQL 8.0 Reference Manual, JSON Data Type, Generated Columns, JSON_TABLE ve InnoDB Indexes. https://dev.mysql.com/doc/refman/8.0/en/

[2] F. Pedregosa vd., “Scikit-learn: Machine Learning in Python,” JMLR, c. 12, ss. 2825–2830, 2011.

[3] R. J. Hyndman ve G. Athanasopoulos, Forecasting: Principles and Practice, 3. baskı, OTexts, 2021. https://otexts.com/fpp3/

[4] J. H. Friedman, “Greedy Function Approximation: A Gradient Boosting Machine,” Annals of Statistics, c. 29, sy. 5, ss. 1189–1232, 2001.

[5] scikit-learn, HistGradientBoostingRegressor, API Reference. https://scikit-learn.org/

[6] Kaggle, Rossmann Store Sales, 2015. https://www.kaggle.com/competitions/rossmann-store-sales

[7] E. F. Codd, “A Relational Model of Data for Large Shared Data Banks,” Communications of the ACM, c. 13, sy. 6, ss. 377–387, 1970.

[8] FastAPI, Documentation. https://fastapi.tiangolo.com/

[9] Streamlit, API Reference. https://docs.streamlit.io/

[10] Plotly, Python Graphing Library. https://plotly.com/python/

[11] SQLAlchemy, SQLAlchemy 2.0 Documentation. https://docs.sqlalchemy.org/en/20/
