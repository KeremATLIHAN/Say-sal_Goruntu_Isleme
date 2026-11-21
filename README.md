# Mikroskobik görüntülerde klasik yöntemlerle hücre sayımı

**Teknik rapor:** PDF ve Word teslim kopyaları, öğrenci bilgileri ve örnek mikroskopi görüntüleri içerdiğinden dersin özel teslim ortamı için ayrı tutulur (yönerge §18.5).

Bu yüksek lisans ara sınav projesi, Fluo-N2DH-GOWT1 görüntülerinde hücreleri bölütler ve bağlı bileşenleri sayar. Notebook, yoğunluk dönüşümlerini, uzamsal filtreleri, sabit ve adaptif eşiklemeyi, Otsu, Hysteresis, morfolojik işlemler ve Watershed'i Development kümesinde inceler. Başlangıç yöntemi ham gri görüntüde Otsu ve 8 komşuluklu bağlı bileşen analizidir.

## Veri seti ve bölünme

Cell Tracking Challenge eğitim arşivini indirip açın. Notebook, proje köküne göre `dataset/Fluo-N2DH-GOWT1/` altında `01` ve `02` görüntü klasörlerini ve `01_GT/TRA` takip anotasyonlarını kullanır. [Resmî veri seti sayfası](https://celltrackingchallenge.net/2d-datasets/) · [Eğitim arşivi](https://data.celltrackingchallenge.net/training-datasets/Fluo-N2DH-GOWT1.zip)

Seçim seed'i **31028**. Referans sayılar, her takip görüntüsündeki benzersiz pozitif etiketlerin sayısıdır.

| Grup | Sekans | Kareler |
|---|---|---|
| Development | 01 | 3, 4, 6, 14, 35, 59, 60, 62, 65, 68 |
| Validation | 01 | 43, 49, 53, 82, 89 |
| Test | 02 | 33–37, 54–58, 75–79 |

Görüntü kimliği sekans ve kare indeksinden oluşur. Sequence 01 ve 02'deki `t035.tif` ayrı görüntülerdir. Bölüm 2’deki `t003`, `t035` ve `t068`, Development kümesinin farklı zaman noktalarını temsil eder. Bu kareler görsel inceleme ve deneysel geliştirmede kullanılmıştır. Üyelikleri bölüm 3’te doğrulanır.

## Kurulum ve çalıştırma

Python 3.13.3 ile doğrulandı. Proje kökünden çalıştırın.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

VS Code'da Jupyter eklentisiyle `main.ipynb` dosyasını açın ve `.venv/bin/python` kernel'ini seçin. Temiz kernel'de hücreleri yukarıdan aşağı çalıştırın. Notebook önce görüntüleri ve veri ayrımını doğrular, ardından Sequence 01 referanslarını sayar. Baseline ve Development deneylerinden sonra üç adayın Validation metriklerini hesaplar. Son hücre, kilitli dosyaları ve Sequence 02 tahminlerini salt okunur olarak doğrular.

## Nihai Pipeline C

1. Logaritmik dönüşüm ve Gaussian 3×3.
2. Global Hysteresis (89, 133).
3. Gaussian σ=35 arka plan tahmini, çıkarma ve yerel kontrast Hysteresis (20, 50).
4. Global maskeyle örtüşmeyen ve alanı 1.000 pikselden büyük adayları seçme.
5. Seçilen adaylarda Binary Hole Filling, global maskeyle birleşim ve 8 komşuluklu bağlı bileşen sayımı.

Pipeline C, düzeltilmiş Validation MAE'si 2,60 ile üç aday arasında en düşük hatayı verdi. Önceki sayımda sıfır etiketi iki kez dışlanıyordu. Beş referans sayı düzeltilip kayıtlı tahminler kare ve yöntem bazında doğrulandı. `final_pipeline.json` içindeki eski Validation metrikleri, kilitleme anının tarihsel kaydıdır.

## Dosyalar ve Test kilidi

| Dosya | İçerik |
|---|---|
| `main.ipynb` | Deneysel geçmiş, klasik yöntemler, karşılaştırmalar ve kilit doğrulaması |
| `selected_frames.csv` | Seed, sekans, kare ve Test blokları |
| `experiments.csv` | Development yöntemleri, parametreleri, MAE ve RMSE |
| `validation_results.csv` | Kare başına referans, tahmin, hata ve süre, ayrıca yöntem başına MAE, RMSE ve ortalama süre |
| `final_pipeline.json` | Kilitleme anındaki Pipeline C yapılandırması |
| `test_predictions_locked.csv` | 15 Sequence 02 görüntüsü için kayıtlı Baseline ve Pipeline C tahminleri ve süreleri |

Son hücre üç korunan dosyanın SHA-256 değerlerini kontrol eder, tahmin sayılarını bellekte yeniden hesaplar ve kilitli CSV ile karşılaştırır. Uyuşmazlıkta hata verir. Test anotasyonları ve Test performansı bu çalıştırma akışının dışındadır. Validation süreleri görüntü ve anotasyon okuma hariç, yöntem başına görüntü işleme süresinin ortalamasıdır.

### GitHub teslim kopyası

Bu paketteki [main.ipynb](main.ipynb), gömülü kod çıktıları ve görselleri temizlenmiş GitHub teslim sürümüdür. Tekrarlanabilir görüntü seçimi için notebook, ödev yönergesine göre hesaplanan 31028 seed değerini kullanır. Veri seti, sanal ortamlar ve yerel yedekler teslim paketinin dışındadır.

Yönergeye göre bağımsız Test değerlendirmesinden önce kilitli tahmin ve yapılandırma ayrı bir GitHub commit’iyle kayda alınmalıdır.

## Metodolojik sınırlılıklar

Pipeline C’nin 89/133 ve 20/50 Hysteresis eşikleri ile 1.000 pikselden büyük aday alanı koşulu geliştirme sırasında özellikle `t003` üzerinden belirlenmiştir. Development MAE’si 1,80 bu geliştirme sürecinin sonucudur. Parametre optimizasyonu yapılmayan ayrı Validation kümesinde MAE 2,60, RMSE 2,9326 olmuştur. Development nesne eşleştirmesinde 152 TP, 87 FP ve 69 FN ölçülmüştür. Eksik ve fazla tahminler sayımda birbirini dengeleyebilir. Bu nesne değerlendirmesindeki takip etiketleri, Cell Tracking Challenge'ın ayrı SEG anotasyonlarının yerine geçmez. [Cell Tracking Challenge anotasyon türleri](https://celltrackingchallenge.net/annotations/)

Baseline küçük gürültü bileşenlerini saymaya duyarlıdır. Sequence 01 ve 02 arasındaki yoğunluk, kontrast ve arka plan farklılıkları sabit eşiklerin performansını etkileyebilir.

## Bağımsız Test sonuçları

Kilit commit'i ve SHA-256 değerleri doğrulandıktan sonra Sequence 02'nin 15 sabit karesinin TRA referansları değerlendirilmiştir. Pipeline yeniden çalıştırılmamış, tahminler ve parametreler değiştirilmemiştir. Test MAE/RMSE değerleri Baseline için 2033,33/2041,15, Pipeline C için 2,87/3,04 hücredir. Pipeline C 15 karenin tamamında eksik sayım yapmıştır.

Test sonuçlarını kilitli tahminlerden yeniden oluşturmak için proje kökünde çalıştırın:

```bash
python evaluate_test.py dataset/Fluo-N2DH-GOWT1
```

Bu bağımsız komut, notebook'u veya pipeline'ı çalıştırmadan kilit geçmişini ve dosyaları doğrular, Test TRA etiketlerini okur ve aşağıdaki çıktıları oluşturur:

| Dosya | İçerik |
|---|---|
| [test_results.csv](test_results.csv) | 15 kare × 2 yöntem; referans, tahmin, işaretli/mutlak/kare hata ve kayıtlı süre |
| [test_metrics.csv](test_metrics.csv) | Tüm Test kümesi ve üç blok için MAE, RMSE, ortalama hata ve süre |
| [figures/test_counts_errors.png](figures/test_counts_errors.png) | Üç Test bloğunda referans, tahmin ve işaretli hata |
| [figures/test_mae_comparison.png](figures/test_mae_comparison.png) | Baseline ve Pipeline C Test MAE karşılaştırması |
| [TEST_EVALUATION.md](TEST_EVALUATION.md) | Test protokolü, sonuç tabloları, zamansal ve bilimsel tartışma |

Test değerlendirmesi ayrı commit'te tutulur. Veri seti görüntüleri ve referans maskeleri repository'ye eklenmez.

## Kilit sonrası nesne analizi ve ek deney kayıtları

Nihai rapor, Development, Validation ve Test kümelerinde IoU ve TRA işareti çoğunluk kapsamasına dayalı bire bir eşleşmeleri karşılaştırır. Bu analiz kilitli parametreleri veya tahminleri değiştirmez. Test için kapsama F1 0,891, IoU F1 0,423'tür; kapsama ölçütü resmi DET/TRA puanı değildir.

| Dosya | İçerik |
|---|---|
| [intensity_comparison.csv](intensity_comparison.csv) | 15 Development yoğunluk dönüşümü; özgün notebook kayıtlarından Otsu ve CCL 8 ile karşılaştırma |
| [object_audit_all.csv](object_audit_all.csv) | 30 kare için IoU ve kapsama eşleşmeleri |
| [object_audit_summary.json](object_audit_summary.json) | Grup özetleri, TRA yoğunluğu ve Y04/Y10 maske eşitliği |
| [test_object_audit.csv](test_object_audit.csv) | 15 Test karesine ait ayrıntılı nesne denetimi |
| [analyze_final.py](analyze_final.py) | Kilitli notebook fonksiyonlarıyla analizlerin yeniden üretimi |
| [figures/test_plot.png](figures/test_plot.png) | Test zaman grafiği (Baseline ayrı panelde) |

Kilit sonrası analizi yeniden üretmek için, veri seti yerleştirildikten sonra proje kökünden `python analyze_final.py` komutunu çalıştırın. Varsayılan çıktılar repository'nin dışında, kardeş `cell_count_analysis` klasöründe oluşturulur. Farklı veri ve çıktı konumları için `--dataset` ve `--output` seçenekleri kullanılabilir. Örnek görüntü üzerindeki kontur gösterimi ve morfoloji görseli de yerelde üretilir ve özel teknik raporda sunulur. GitHub notebook'u kilitli, çıktı görselleri temizlenmiş teslim sürümüdür; özgün görselli notebook yerel kaynak projede korunmaktadır.
