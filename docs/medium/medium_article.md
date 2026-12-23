# Bir satış tahmini MySQL'e nasıl geri döner?

Bir mağaza müdürü gelecek haftanın vardiyalarını hazırlarken iki farklı bilgiye ihtiyaç duyar. Geçmiş satışlar talebin düzeyini, gelecek planı ise mağazanın hangi günlerde açık olacağını gösterir. Rossmann örneğinde geçmiş ve plan dosyalarının mağaza sayısı bile farklı. Bu yüzden satış toplamlarını yan yana koymadan önce hangi mağazaların karşılaştırılabileceğini belirlemek gerekiyor.

## Satışın iki gösterimi

İlişkisel şemada bir mağazanın özellikleri tek satırda duruyor. Satış günü o satıra anahtarla bağlanıyor. JSON deneyinde aynı özellikler her güne gömülüyor. Aynı mağaza ve tarih anahtarlarını iki yoldan da okuyup bütün değerleri kontrol etmek, olası süre farkını yorumlamanın ilk koşulu.

## Bugünkü satış yarının bilgisi olabilir

Mağaza ortalamasını tüm tablo üzerinden hesaplamak, tahmin edilecek günün satışını modele taşır. Burada her eğitim satırı yalnız önceki günleri görür. Doğrulama başladığında geçmiş özetleri sabitlenir. Üç doğrulama döneminin ortalama RMSPE değeri en düşük olan aday seçilir ve son 48 günde sınanır.

## Karar ekranına dönüş

Modelin sonuçları bir sürüm numarasıyla MySQL'e yazılır. Panel bu sonuçları FastAPI'den alır. Aynı mağazaya promosyonlu ve promosyon olmadan bakmak, modelin tepkisini anlamaya yardım eder. Bu fark tek başına kampanyanın neden olduğu ek geliri göstermez.

## Verinin yapısı tahmini nasıl etkiledi?

<!-- metin -->
HGB modeli, üç doğrulama döneminde ortalama %15,50 RMSPE ile seçildi. Ayrılmış testte RMSPE %13,50, referansta %14,11 oldu. Model, %4,345 göreli iyileşmeyle %10 hedefini karşılayamadı. Tahmin aralığının testteki kapsama oranı %81,18 oldu.

![Gerçek satış ve tahmin](../report/backtest.png)

1 Ağustos–17 Eylül 2015 için 856 mağazada 41.088 günlük kayıt üretildi. 5.984 kapalı günde satış ve sınırlar sıfırdır. Toplam satış tahmini 241.253.966,35 € oldu. Her üç 48 günlük dönemde de verisi bulunan 676 mağazanın tahmini 193.614.009,70 €, 364 gün önceki satışı 187.421.206,00 €, önceki 48 gündeki satışı 198.195.963,00 € oldu. 180 mağaza karşılaştırmanın dışında kaldı.

Tam veri okumasının medyan süresi ilişkisel görünümde 12,10 sn, JSON yolunda 11,92 sn oldu. Veri ve indeksler sırasıyla 68,89 ve 383,97 MiB yer kapladı. Aynı ayarların iki kaynaktaki test RMSPE farkı 0,00000, MAE farkı 0,000 € olarak ölçüldü.

Mağaza 1 için Ocak–Mart 2015 aralığında JSON sorgusunun medyan süresi indeks öncesi 392,818 ms, indeks sonrası 1,520 ms oldu. İndeksli JSON toplam 383,97 MiB yer kapladı. 

Sorgu planında İlişkisel → range (PRIMARY), JSON → ALL (indeks yok), İndeksli JSON → range (ix_docs_store_date). Bu ölçümler tek makineye ve bu veri kümesine özgü. Bir mağazaya ait günleri aramakla bütün satışları toplamak farklı sorgular. İndeks kararını en sık kullanılan sorguya göre vermek gerekiyor.

![Veri yapıları ve süreler](../report/benchmark.png)
<!-- /metin -->

Veri kaynağı [Kaggle Rossmann Store Sales](https://www.kaggle.com/competitions/rossmann-store-sales).
