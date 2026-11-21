# Bağımsız Test değerlendirmesi

## Protokol ve yeniden üretilebilirlik

`d9bb39f86bc42a90058e7df7f80407c13d137617` kilit commit'inin ardından `d746f4b68f9fc6c09b24761335858c46c753596b` deney kaydı oluşturulmuştur. Test değerlendirmesinden önce iki commit'in ardışıklığı, kilitlenmiş notebook'un içeriği ve üç SHA-256 değeri doğrulanmıştır. Test referansları ancak bu kontrollerden sonra okunmuştur. Pipeline yeniden çalıştırılmamış, eşikler değiştirilmemiş ve kareler yeniden seçilmemiştir.

Veri seti eğitim arşivindeki Sequence 02, `02_GT/TRA/man_trackNNN.tif` dosyaları kullanılmıştır. Referans, her TIFF'te sıfır hariç benzersiz pozitif etiket sayısıdır. Tahminler `test_predictions_locked.csv` dosyasından alınmıştır. Hata = tahmin − referans; MAE = mutlak hataların ortalaması; RMSE = kare hatalarının ortalamasının karekökü.

```bash
python evaluate_test.py dataset/Fluo-N2DH-GOWT1
```

Bu komut yalnızca değerlendirme verisini okur; segmentasyon veya tahmin üretmez. `test_results.csv` kare ve yöntem başına, `test_metrics.csv` ise yöntem ve blok başına metrik içerir. İşlem süreleri önceden kilitlenmiş tahmin kayıtlarından alınır.

## Kare bazında sonuçlar

| Blok | Kare | Referans | Baseline | Pipeline C | C mutlak hata |
|---:|---:|---:|---:|---:|---:|
| 1 | 33 | 25 | 1698 | 22 | 3 |
| 1 | 34 | 25 | 1835 | 21 | 4 |
| 1 | 35 | 26 | 1813 | 22 | 4 |
| 1 | 36 | 27 | 1874 | 22 | 5 |
| 1 | 37 | 27 | 1889 | 24 | 3 |
| 2 | 54 | 31 | 2248 | 28 | 3 |
| 2 | 55 | 31 | 2179 | 29 | 2 |
| 2 | 56 | 31 | 2213 | 28 | 3 |
| 2 | 57 | 31 | 2189 | 30 | 1 |
| 2 | 58 | 31 | 2222 | 29 | 2 |
| 3 | 75 | 31 | 2189 | 30 | 1 |
| 3 | 76 | 31 | 2186 | 28 | 3 |
| 3 | 77 | 31 | 2077 | 28 | 3 |
| 3 | 78 | 31 | 2081 | 28 | 3 |
| 3 | 79 | 31 | 2247 | 28 | 3 |

| Yöntem | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test ort. süre (s) |
|---|---:|---:|---:|---:|---:|
| Baseline | 750,00 | 751,4197 | 2033,3333 | 2041,1545 | 0,001143 |
| Pipeline C | 2,60 | 2,9326 | 2,8667 | 3,0441 | 0,138775 |

Validation değerleri düzeltilmiş `validation_results.csv` kaydından alınmıştır; tarihsel kilit JSON'undaki eski Validation değerleri değiştirilmemiştir.

![Zamansal sayımlar ve işaretli hata](figures/test_counts_errors.png)

![Test MAE karşılaştırması](figures/test_mae_comparison.png)

## Tartışma

Pipeline C'nin Development MAE'si 1,80, Validation MAE'si 2,60 ve bağımsız Test MAE'si 2,87'dir. Test hatası Validation'a göre 0,27 hücre artmıştır. Baseline'ın Sequence 02'deki çok büyük fazla sayımları ham Otsu maskesindeki küçük bağlı bileşenlere duyarlılıkla uyumludur; nesne başına eşleştirme yapılmadığından her bir fazla bileşenin kaynağı doğrulanmış değildir. Pipeline C'nin ortalama işlem süresi yaklaşık 139 ms'dir ve Baseline'dan yaklaşık 121 kat uzundur.

Pipeline C, 15 karenin tamamında eksik sayım yapmıştır (ortalama işaretli hata −2,87; tam eşleşme 0/15). En küçük hata t057 ve t075'te bir hücre, en büyük hata t036'da beş hücredir. Blok MAE'leri sırasıyla 3,80, 2,20 ve 2,60'tır. İlk blokta referans 25'ten 27'ye yükselirken tahmin 22'den 24'e yükselmiş, fakat arada dalgalanmıştır. İkinci ve üçüncü blokta referans 31'de sabitken değişen tahminler görüntüye bağlı sayım kararsızlığına işaret eder. Blokların arasındaki kareler değerlendirilmediğinden bu boşluklar üzerinden sürekli zaman serisi yorumu yapılmamalıdır.

Eksik sayımın olası nedenleri zayıf kontrastlı hücrelerin eşik altında kalması, birleşik hücre bölgelerinin tek bağlı bileşen olarak sayılması ve alan/örtüşme kısıtlarının gerçek adayları elemesidir. Bunlar sayısal bulgularla uyumlu hipotezlerdir; test maskeleri yeniden üretilmediğinden kesin neden olarak sunulamaz. Tek tek hücre eşleşmeleri veya piksel düzeyinde SEG başarısı bu değerlendirmede ölçülmemiştir. Ayrıca 15 görüntü üç ardışık bloktan geldiği için istatistiksel olarak bağımsız 15 örnek değildir. Başka sekans ve veri setlerine genelleme iddiası sınırlıdır. Test verilerine göre parametre ayarlanmamıştır; ileride geliştirme yapılırsa yeni ve bağımsız test verisi kullanılmalıdır.
