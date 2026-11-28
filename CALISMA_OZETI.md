# Turbojet Tasarım Çalışması — Yapılanların Özeti

Tarih: 27.11.2026

---

## 1. Bilgisayar ve yetenek taraması
- Bilgisayardaki uygulamalar tarandı.
  - **SolidWorks 2027 Student**: CAD, montaj ve SolidWorks Simulation (FEA) için kullanılabilir. Flow Simulation kurulu değil.
  - **Python 3.14** kurulu.
  - WSL ve Docker yok.
- **F135 sorusu**: Gerçek tasarım verileri ITAR kapsamında gizli. Bu yüzden yalnızca kavramsal bir "F135 benzeri" model yapılabileceği açıklandı ve basit turbojetle başlamaya karar verildi.
- SolidWorks MCP bağlantısı eski bir SolidWorks oturumuna bağlı kaldığı için çalışmadı. Bunun yerine **PowerShell + COM (late binding)** ile SolidWorks API'si doğrudan kullanıldı.

## 2. Model jet: 0D çevrim tasarımı
- [cycle.py](cycle.py): 0D Brayton çevrimi.
  - Bileşenler: radyal kompresör → yanma odası → tek kademe eksenel türbin → yakınsak nozul.
  - Kayma faktörü ve güç giriş faktörü dahil. `analiz()` fonksiyonu başka motorlarda da kullanılabiliyor.
- Tasarım hedefi: **100 N itki**, basınç oranı 2,5, türbin giriş sıcaklığı 1000 K, η_c = 0,75, η_t = 0,80.
- Sonuçlar ([sonuclar.txt](sonuclar.txt)):

  | Büyüklük | Değer |
  |---|---|
  | Hava debisi | 0,2525 kg/s |
  | Devir | 101.674 rpm |
  | Çark çapı | 66 mm |
  | Egzoz hızı | 389 m/s |
  | Yakıt tüketimi (TSFC) | 166 g/(N·h) |

## 3. Model jet: ilk CAD (v1)
- [build_turbojet_v1.ps1](build_turbojet_v1.ps1) 8 parça üretiyor:
  - Mil, Kompresör çarkı (12 kanat), Gövde, Mil tüneli, Yanma odası
  - NGV (21 kanat), Türbin (27 kanat), Kuyruk konisi
- Montaj, girişim kontrolü ve 3 görsel `cad/` klasöründe.
- Sonuç: **0 girişim**, toplam kütle 2,33 kg.

## 4. Gerçek tarihî prototip: Whittle WU (1937)
- 1920–30'ların seçenekleri karşılaştırıldı. Belgeleri en iyi durumda olduğu için **Power Jets WU** seçildi.
- [wu_cycle.py](wu_cycle.py) çevrim doğrulaması:
  - Tasarım verimleriyle itki 5.879 N; kaynakta 6.180 N (yaklaşık %5 fark).
  - 1937 teknolojisine uygun gerçekçi verimlerle itki yaklaşık 4.070 N.
- [sw_lib.ps1](sw_lib.ps1): ortak SolidWorks modelleme kütüphanesi yazıldı.
- [build_wu.ps1](build_wu.ps1) 10 parça üretiyor:
  - Çift taraflı Ø482,6 mm çark, her yüzde 30 kanat
  - Tek yanma odası, sarmal kanal
  - NGV'siz türbin ve türbin salyangozu, 66 kanatlı türbin
  - Egzoz ve diğer parçalar
- Sonuç: **0 girişim**, 440 kg. Kütlenin yüksek olma sebebi dolu mil ve 5 mm sac kalınlığı.
- Ölçü tablosunda her ölçünün kaynaktan mı geldiği yoksa tahmin mi olduğu işaretli. Motorun iç yerleşimi temsili.

## 5. 1D meanline tasarımı (CFD öncesi aşama)
- [meanline.py](meanline.py) şu hesapları yapıyor:
  - **Kompresör**: inducer hız üçgenleri, Stanitz kayma faktörü, çark çıkışı, kanatsız difüzör, disk gerilmesi
  - **Türbin**: ortalama çap ve serbest girdap kesitleri, ψ, φ, reaksiyon, Zweifel, AN² gerilmesi
  - **Yanma odası**: referans hız, gazın kalış süresi, basınç kaybı faktörü
  - **CFD sınır koşulları**: [cfd_sinir_kosullari.json](cfd_sinir_kosullari.json)
  - **Hız üçgeni grafikleri**: `ucgen_*.svg`
- **Model jet v1'de bulunan hatalar:**
  - Çark çıkış genişliği 2 mm; bu genişlikte çıkış **boğuluyor** (debi geçmiyor).
  - 12 kanatta kayma faktörü 0,835 → basınç oranı 2,36, itki 98 N.
  - Türbinin Zweifel katsayısı 1,68 (kanatlar çok seyrek, yük fazla).
- **Whittle WU bulguları:** Bunlar gerçek WU motorunun da tarihî sorunlarıydı.
  - Çark çıkışında Mach 1,12.
  - Difüzör çıkışında akış 84° ile neredeyse çember boyunca dönüyor.
  - Türbin yükü ψ = 2,0, sınırda.

## 6. Model jet v2: düzeltilmiş CAD (`cad_v2/`)
- [build_turbojet.ps1](build_turbojet.ps1) ile yapılan değişiklikler:
  - **Çark**: çıkış genişliği 2 → 5,5 mm; **12 ana + 12 ara kanat** (ara kanatlar 15°'lik açılı düzlemde).
  - **Gövde**: çarkı saran kısım yeniden çizildi, kanat ucu ile arasında 0,4–0,7 mm boşluk var. Difüzör 6,7 mm.
  - **NGV**: kamburlu kanat, akışı 0°'den 66°'ye çeviriyor.
  - **Türbin**: 40 kamburlu kanat, kord 7,6 mm, Zweifel 0,81.
  - **Burulma**: NGV ve türbin kanatları göbek, orta ve uç kesitlerinden **loft** ile kuruldu (serbest girdap açıları).
  - **Inducer**: radyal elemanlı kamburluk eklendi, θ(x) = 0,242·(1−ξ)³. Giriş açıları göbekte 28,6°, uçta 59,5°; meanline akış açılarıyla birebir.
- Whittle WU türbinine de burulmalı, kamburlu impuls kanatları verildi.
- [sw_lib.ps1](sw_lib.ps1)'e eklenen fonksiyonlar: `Blade-Pts`, `Loft-Blade`, `Loft-Sections`, `Add-AnglePlane`, `Sk-Z`, `Close-All`.
- Yardımcı betikler:
  - [snap_views.ps1](snap_views.ps1): montajdan seçili parçaların görselini alır.
  - [export_step.ps1](export_step.ps1): parçaları ve montajı STEP olarak dışa aktarır (`cad_v2/step/`, `cad_wu/step/`).
- Her yeniden kurulumda: **0 girişim**, her parça tek gövde, model jet toplam kütlesi 2,35 kg.
- v2 meanline sonucu: basınç oranı 2,54, **itki 101 N**, TSFC 165 g/(N·h).

## 7. CFD araçlarının kurulumu (kullanıcı izniyle)
- **SU2 v8.6.0** (Windows, OpenMP sürümü): github.com/su2code adresinden `tools/su2/` klasörüne indirildi.
- **gmsh 4.15**, **numpy**, **matplotlib**: pip ile kuruldu.

## 8. Türbin orta kesiti: 2B kanat kafesi CFD'si
- [cascade.py](cascade.py): `mesh` → `run` → `post` adımlarıyla çalışıyor.
  - Ağ: gmsh, periyodik 2B kafes, yaklaşık 28.500 hücre. Kanat çevresinde ilk hücresi 4 µm (y+ ≈ 1) olan sınır tabakası.
  - Çözüm: SU2 RANS, türbülans modeli k-ω SST, rotorla birlikte dönen eksen takımında.
- **1. tur** (`cfd/turbin_kafes/`):
  - Debi 0,52 kg/(s·m); meanline 0,51 → **meanline doğrulandı**.
  - Kayıp katsayısı Y = 0,096.
  - Sapma +5,4°; tasarımda 3° varsayılmıştı. Kanat akışı tasarımdan 2,4° az çeviriyor.
- **Düzeltme**: türbin firar açıları 2,4° artırıldı (orta kesitte −55,3° → −57,7°). CAD yeniden kuruldu.
- **2. tur** (`cfd/turbin_kafes_v2/`):
  - Çıkış akış açısı **−52,5°**; hedef −52,3° → **tutuyor**.
  - Y = 0,093, en yüksek Mach 0,83.

## 9. Kompresör çarkı: 3B CFD (Euler, dönen çerçeve)
- [compressor_cfd.py](compressor_cfd.py) ile kuruldu.
  - Geometri: 30°'lik periyodik sektör (1 ana + 1 ara kanat). STEP dosyasından gmsh OCC ile akış hacmi çıkarıldı.
  - Ağ: 598 bin dört yüzlü hücre. Kanat ucu boşluğu ve r = 40 mm'ye kadar difüzör dahil.
- **Iraksama sorunları ve çözümleri**:
  - Tam devirle aniden başlatınca çözüm ıraksadı → devir kademeli artırıldı (`RAMP_MOTION_FRAME`).
  - Çıkış basıncı büyük adımlarla artırılınca yine ıraksadı → 0,25 barlık küçük adımlara geçildi.
- **Çıkış basıncı–debi karakteristiği** (1. mertebe çözüm):

  | Çıkış statik basıncı | Debi | Yorum |
  |---|---|---|
  | 0,83–1,28 bar | 0,276 kg/s | boğulma debisi |
  | 1,53 bar | 0,266 kg/s | |
  | 1,78 bar | 0,220 kg/s | |
  | 2,07 bar (meanline hedefi) | debi çöktü, ıraksadı | **stall/surge bölgesi** |

- **2. mertebe çözüm, 1,60 bar çıkış basıncında**:

  | | CFD | Meanline |
  |---|---|---|
  | Debi | 0,238 kg/s | 0,2525 kg/s |
  | Toplam basınç oranı | **2,53** | 2,54 |
  | Kayma faktörü σ | **0,886** | 0,918 (Stanitz) |

- **Çıkarımlar**:
  - Ara kanatlar kaymayı Stanitz formülünün öngördüğü kadar azaltmıyor; σ yaklaşık 0,886.
  - Basınç oranı tutuyor, ama tasarım debisinde değil; debi yaklaşık %6 eksik.
  - Meanline'ın difüzörde öngördüğü statik basınç kazanımı iyimser. **Kanatlı difüzör** gerekli.
  - Toparlamak için olası düzeltmeler:
    - devri yaklaşık %3 artırmak, ya da
    - inducer ve kanatlar arası boğaz alanını büyütmek.
  - Euler çözümünde verim (0,84) fiziksel kaybı değil, yalnızca sayısal kaybı gösterir. Gerçek verim için RANS çözümü gerekir.

## 10. Kompresör düzeltmesi (model jet v3)
- **Meanline'ı CFD'ye göre ayarlama**
  - [meanline.py](meanline.py)'de kayma faktörü artık dışarıdan verilebiliyor; 3B CFD'den gelen σ = 0,886 kullanıldı.
  - Tasarım işini sağlamak için devir **103.470 rpm**'e çıktı (+%1,8).
  - Sonuç: basınç oranı 2,54, itki 101 N korunuyor.
  - Türbin açıları yaklaşık 1° değişiyor; CAD'deki açılar korundu.
- **Kanatlı difüzör tasarımı**: `kanatli_difuzor()` fonksiyonu yazıldı.
  - 17 kanat, r 35,5 → 45 mm, genişlik 6,7 mm.
  - Kanat açısı (radyalden) 72,7° → 55°.
  - İlk denenen 40° çıkış açısında alan oranı 3,3 çıktı; akış ayrılma riski yüksek olduğu için bırakıldı.
- **CAD**: difüzör kanatları mil tüneli parçasının ön plakasına eklendi.
  - Yeni sw_lib fonksiyonu `DiffVane-Pts`: logaritmik sarmal kamburluk.
  - Sonuç: **0 girişim**, tek gövde.
  - Görsel: `cad_v2/v3_1_difuzor.png`.
- **Difüzörün 2B RANS CFD'si**: [diffuser_cfd.py](diffuser_cfd.py), `cfd/difuzor_2b/`.
  - Ağ: 33.600 hücre, dönme periyodik, sınır tabakası dahil.
  - Girişte noktaya göre değişen akış yönü verildi (SU2 giriş profili dosyası).

  | | CFD | Meanline / kanat |
  |---|---|---|
  | Debi | 0,260 kg/s | 0,2525 |
  | Statik basınç r3 → r4 | 1,76 → **2,37 bar** | — |
  | Basınç kazanım katsayısı Cp | **0,54** (tipik 0,5–0,7) | 0,77 (iyimser) |
  | Toplam basınç kayıp katsayısı ζ | 0,094 | 0,12 varsayılmıştı |
  | Çıkış akış açısı | 64,7° | 55° (kanat) → **9,7° sapma** |
  | En yüksek Mach | 1,04 (kanat giriş kenarında) | — |

  - Emme yüzeyinde ayrılma izleri görülüyor; artıklar 10⁻⁵·⁷'de kaldı (hafif kararsızlık).
  - Debi dengesi %0,5 içinde.
- **Değerlendirme**
  - Kanatlı difüzör çalışıyor: kanatsız difüzörde ulaşılamayan statik basınç kazanımı sağlanıyor.
  - İyileştirme seçenekleri: kanat sayısını 21–23'e çıkarmak ya da çıkış açısını yaklaşık 60°'ye çekmek. Bu, sapmayı ve ayrılmayı azaltır.
  - 2B modelde yan duvar kayıpları yok; gerçek kayıp daha yüksek olur.
- **Difüzör varyantı (21 kanat, 60° çıkış açısı)** daha kötü çıktı (`cfd/difuzor_2b_z21_a60/`).
  - Cp 0,37, ζ 0,165.
  - Boğazda Mach 1,35'e çıkıldı, akış boğuldu; debi 0,241 kg/s'de kaldı.
  - Bu yüzden **17 kanat / 55° tasarımı CAD'de korundu**.
- **Çark 103.470 rpm'de yeniden çözüldü** (Euler, `cfd/kompresor_euler_103470/`).
  - Sıfırdan başlatılan çözüm ıraksadı. Bunun yerine 101.674 rpm'deki yakınsamış çözüm başlangıç alındı.
  - Çıkış statik basıncı 1,65 bar'da:

  | | CFD |
  |---|---|
  | Debi (giriş / çıkış) | 0,241 / 0,246 kg/s (dengesizlik %2,4, tam yakınsamadı) |
  | Kayma faktörü σ | **0,890** (önceki devirde 0,886, tutarlı) |
  | Toplam basınç oranı | **2,65** (gereken 2,54) |

  - Önceki devirdeki karakteristik eğimine göre çıkış basıncı ~1,60 bar'a indiğinde debi 0,2525 kg/s'ye çıkar ve basınç oranı yaklaşık 2,6 olur.
  - **Sonuç: kompresör artık tasarım noktasını Euler doğruluğunda karşılıyor.**
  - Sürtünme kayıpları Euler'da yok. Bu yüzden gerçek verim ve basınç oranının RANS ile doğrulanması gerekiyor; η_c = 0,75 varsayımının payı buna yetmeli.

## 11. Türbin: göbek ve uç kesitleri, v4 yeniden tasarımı
- [cascade.py](cascade.py) genişletildi:
  - Kesit seçimi `KAFES_KESIT` (göbek / orta / uç), tasarım sürümü `KAFES_SURUM`.
  - Girdap dağılımı Cθ2 ∝ r^n olarak verilebiliyor.
  - Çalışma noktası 103.470 rpm.
- **v3 (serbest girdap) sonuçları** (`cfd/turbin_kafes_v3_*`):

  | Kesit | Reaksiyon | Kayıp katsayısı Y | Not |
  |---|---|---|---|
  | Göbek | −0,35 | **0,726** | akış kanatlar arasında yavaşlıyor, basınç yüzeyinin arkasında ayrılma |
  | Orta | 0,23 | 0,092 | |
  | Uç | 0,51 | 0,068 | debi %17 eksik; sapma payı fazla verilmiş, boğaz dar |

- **v4: sabit girdap ("sabit lüle açısı") tasarımı**
  - NGV çıkış açısı tüm açıklıkta 66,3°.
  - Rotor kanat açıları (göbek / orta / uç): giriş 46,1° / 37,3° / 21,0°, çıkış −51,7° / −57,7° / −61,9°.
  - CAD yeniden kuruldu: 0 girişim.
- **v4 sonuçları** (`cfd/turbin_kafes_v4_*`):
  - Göbek: **Y 0,726 → 0,153** (5 kat iyileşme).
  - Uç: Y 0,073.
  - Kalan farklar: göbekte çıkış açısı hedeften 4° fazla, uçta 3° az. Bir sonraki açı iterasyonunda düzeltilecek.

## 12. Mukavemet (kendi sonlu eleman çözücümüz)
- **SolidWorks Simulation** eklentisi bu kurulumda kayıtlı değil, API ile yüklenemedi. Hazırlanan [fea.ps1](fea.ps1) betiği bu yüzden kullanılamadı.
- **Kendi çözücümüz: [fem_rotor.py](fem_rotor.py)**
  - Ağ: gmsh ile tek periyodik sektör, doğrusal dört yüzlü elemanlar.
  - Yük ve sınır koşulları: merkezkaç yükü, döngüsel simetri. Mil deliği eksenel ve çevresel yönde tutulu, radyal yönde serbest.
  - Çözüm: scipy ile (kullanıcının verdiği yetkiyle PyPI'den kuruldu).
- **Kompresör çarkı** (7075-T6, 103.470 rpm, 150 bin eleman):
  - Mil deliği bölgesi: 284 MPa (%99,5); delik kenarında en yüksek 397 MPa.
  - Analitik tahmin ~300 MPa → tutarlı.
  - Akma dayanımına göre güvenlik katsayısı (akma 503 MPa) yaklaşık 1,3–1,8. %10 aşırı devirde gerilme 1,21 kat artar → sınırda.
  - Öneri: mil deliği çevresine kalınlaştırılmış göbek (hub boss) eklemek ya da daha yüksek dayanımlı alaşıma geçmek.
- **Türbin** (v4, 107 bin eleman; ağ yakınsaması kontrol edildi):
  - Kanat ortalaması 140 MPa; kanat kökü ortalaması 239 MPa (analitik AN² tahmini 200 MPa).
  - Disk deliği ortalaması 217 MPa, en yüksek bölgede (%99,5) 432 MPa.
  - Firar kenarı kökündeki keskin köşede tekil gerilme (850 MPa) → radyüs (fillet) şart.
  - Kanadın çalışma sıcaklığı yaklaşık 650 °C. Bu sıcaklıkta **AISI 304 yetmez** (akma dayanımı ~100 MPa).
  - **Malzeme: Inconel 713C döküm blisk** (650 °C'de akma ~700 MPa). Ayrıca 0,5 mm kök radyüsü.
- Sınırlama: termal gerilmeler ve sünme (creep) hesaplanmadı.
- **Inconel 713C ile tekrar ve kök radyüsü** ([fea/fea_degerlendirme.txt](fea/fea_degerlendirme.txt)):
  - CAD'de kök radyüsü API ile denendi (sw_lib `Root-Fillet`) ama oluşmadı: kanat yüzeyi poligon parçalı, 26 küçük yüz birleşiminde fillet oturmuyor. Üretim modelinde spline kesitli kanat gerekir.
  - Radyüsün etkisi gerilme yığılması katsayısıyla hesaplandı: Kt ≈ 1,5 → kök tepe gerilmesi ≈ 355 MPa.

  | Bölge | Gerilme | Güvenlik katsayısı |
  |---|---|---|
  | Kanat kökü (~600–650 °C) | ≈355 MPa (tepe) | akmaya **2,1**, 1000 saat kopmaya **1,7** |
  | Disk deliği (~450 °C) | 429 MPa | akmaya **1,7**; %10 aşırı devirde **1,4** |
  | Kanat ortası | 140 MPa | 5,3 |

  - **Sonuç: Inconel 713C döküm blisk ve R0,5 kök radyüsüyle türbin kabul edilebilir paylarda.**
  - Eksik: termal gerilme, sünme birikimi, titreşim (Campbell) analizi.

## 13. Yanma odası ön tasarımı
- [yanma.py](yanma.py) → [yanma_tasarim.txt](yanma_tasarim.txt) ve `yanma_delikler.json`.
  - Yakıt 4,6 g/s, genel eşdeğerlik oranı φ 0,27.
  - Gömlek basınç düşümü %4 → delik jet hızı 97 m/s.
  - Hava dağılımı: buharlaştırıcı çubuklar %10, birincil %15 (φ ≈ 1,07), ikincil %15, seyreltme %45, duvar soğutma %15.
  - Delikler (dış + iç sıra): birincil ve ikincil 12×Ø4,8 + 6×Ø4,0; seyreltme 12×Ø8,4 + 6×Ø7,0 mm.
- **CAD**: 6 buharlaştırıcı çubuk (Ø4/Ø3 mm) ve 3 sıra delik eklendi.
  - Yeni sw_lib fonksiyonu `Radial-Holes`.
  - Sonuç: 0 girişim. Görsel `cad_v2/v3_2_yanma.png`.
  - Gömlek malzemesi olarak Hastelloy X önerilir (kütüphanede olmadığı için CAD'de AISI 304).
- Sınırlama: duvar soğutma delikleri (Ø0,8–1 mm) CAD'de yok.

## 14. Tasarım dışı çalışma (motor eşleştirmesi)
- [offdesign.py](offdesign.py) → [offdesign_sonuclar.txt](offdesign_sonuclar.txt), `offdesign_harita.png`, `offdesign_performans.png`.
- **Kompresör haritası**: yarı ampirik, CFD ile ayarlı.
  - Kayma faktörü σ = 0,886.
  - Boğulma debisi tasarım debisinin 1,11 katı, surge sınırı 0,80 katı.
  - Radyal kanatlı çark için düşük debide iş artışı modele dahil.
- **Türbin ve nozul**: lüle kapasite denklemiyle modellendi.
  - Türbin etkin alanı 8,40 cm², nozul 14,98 cm²; ikisi de tasarım noktasından ayarlandı.
  - Türbin verimi sabit 0,80 kabul edildi.
- **Yöntem**: her devirde debi, türbin giriş sıcaklığı (TIT) ve türbin basınç oranı üç denklemle çözüldü: türbin kapasitesi, güç dengesi, nozul kapasitesi. Tarama %105'ten %35'e, %1 adımlarla.

  | Devir | Debi | PR_c | TIT | İtki | Yakıt | Surge payı |
  |---|---|---|---|---|---|---|
  | %105 | 0,268 kg/s | 2,75 | 1047 K | 119 N | 5,2 g/s | %27,5 |
  | %100 | 0,253 | 2,54 | 1000 K | 103 N | 4,6 | %26 |
  | %80 | 0,189 | 1,87 | 897 K | 55 N | 3,1 | %17 |
  | %70 | 0,158 | 1,63 | 881 K | 39 N | 2,6 | %11 |
  | %55 | 0,110 | 1,36 | 919 K | 21 N | 2,0 | −%1 |
  | %45 | 0,076 | 1,22 | 1049 K | 12 N | 1,7 | −%16 |
  | %40 | 0,057 | 1,17 | 1220 K | 8 N | 1,6 | −%29 |

- **Çıkarımlar**
  - En düşük TIT %70 devirde 881 K.
  - **Kendi kendini sürdürme devri** yaklaşık %45 (TIT ≤ 1100 K kalan en düşük devir). Türbin verimi sabit alındığı için bu tahmin iyimser.
  - **Rölanti önerisi: %70 (72.400 rpm)**, itki 39 N, yakıt 2,6 g/s. Bu devirde surge payı %11.
  - Çalışma çizgisi **~%55 devrin altında surge sınırını geçiyor**. Sabit geometrili küçük jetlerde tipik bir durum.
  - İlk çalıştırmada bu bölgeden hızlı geçmek gerekir: marş motoru ~%30–35 devre kadar döndürmeli, yakıt kademeli verilmeli. Gerekirse kompresör çıkışına tahliye valfi eklenebilir.
- **%70 devir CFD doğrulaması** ([compressor_lowspeed.py](compressor_lowspeed.py), `cfd/kompresor_euler_72429/`)
  - 103.470 rpm çözümünden başlanıp devir rampayla indirildi, ardından çıkış basıncı adım adım artırıldı.

  | Çıkış basıncı | Debi | Basınç oranı |
  |---|---|---|
  | 1,10 bar | 0,225 kg/s | 1,56 |
  | 1,20 bar | 0,193 kg/s | 1,60 |
  | 1,28 bar | 0,172 kg/s | 1,64 |
  | 1,35 bar | 0,135 kg/s | 1,70 (son kararlı nokta) |
  | 1,42 bar | 0,07 kg/s | akış çöktü: **stall/surge** |

  - Bu devirde surge debisi tasarım debisinin ~0,74 katı (tasarım devrinde 0,80). Boğulma debisi ≥1,27 katı (tasarım devrinde 1,11). Harita bu iki devre göre doğrusal ayarlandı.
  - **Güncel sonuçlar**: %70'te surge payı **%20** (CFD noktalarından doğrudan %22). Çalışma çizgisi surge sınırını ~%47 devrin altında geçiyor.
  - **Rölanti önerisi: %60 devir (62.000 rpm)**, itki 26 N, surge payı %15. %55'te payı %11; %70'in altında surge sınırı uzatma olduğu için temkinli seçim.
- Kalan belirsizlik: %70'in altında harita uzatma; türbin verimi sabit kabul edildi.

## 14b. Türbin açılarının son iterasyonu
- **v5** (göbek −47,7°, uç −64,9°), `cfd/turbin_kafes_v5_*`:
  - Uç: çıkış açısı **hedefte** (−59,2°, hedef −59,0°), Y 0,074.
  - Göbek: açı hedefte (−44,7°), ama Y 0,153'ten 0,252'ye çıktı. Boğaz genişleyip debi arttı ve emme yüzeyinde Mach 1,30'luk süpersonik bölge oluştu.
- **Son türbin**: göbek v4 (−51,7°, Y 0,153) + orta (−57,7°, Y 0,092) + uç v5 (−64,9°, Y 0,074). CAD kuruldu, 0 girişim, STEP güncel.
- Uçtaki debi eksikliği (2B'de %22) 3B'de radyal yeniden dağılımla göbeğe kayar. 3B türbin CFD'siyle doğrulanmalı.

## 16. Detay tasarım: titreşim, termal gerilme, üretim CAD'i, teknik resimler
- **Üretim türbin kanadı**
  - Kesitler artık spline (sw_lib: `Add-SplineProfile`, `Loft-Blade ... $true`).
  - Desenlemeden sonra 160 kök kenarına **R0,5 fillet** verildi (`Root-Fillet-Body`). Seçim `SelectByRay` ile; `SelectByID2` late binding'de tip hatası veriyor.
- **Mukavemet, gerçek radyüsle** (Inconel 713C):
  - Kök radyüsü bölgesi en yüksek 390–410 MPa, %99 değeri ~345 MPa. İki ağda yakınsadı; Kt tahminiyle (355 MPa) tutarlı.
  - Firar kenarı köşesindeki 800–930 MPa değeri küt kenardan kaynaklanan tekillik. Üretimde firar kenarı yuvarlatılmalı.
- **Termal gerilme** (`FEA_TERMAL=1`):
  - Sıcaklık dağılımı: delik 450 °C → jant 600 °C (parabolik), kanat 650 °C.
  - İlk diskte delik gerilmesi 590 MPa çıktı (güvenlik katsayısı 1,25) → **kalınlaştırılmış göbek** (eksenel 9,5 → 14 mm).
  - Sonra delik 501 MPa (termal dahil): güvenlik katsayısı akmaya 1,48; %10 aşırı devirde ~1,28. Kök 360 MPa.
- **Campbell analizi** ([campbell.py](campbell.py), [fea/campbell.txt](fea/campbell.txt)):
  - Döngüsel simetri ND0 modları; merkezkaç sertleşmesi ve spin yumuşaması dahil.
  - **Çark**: ilk mod 8,2 kHz. Tasarım devrinde EO17 (difüzör) ile pay −%19 / +%22. Geçiş rezonansları %56, %77 ve %81 devirde; bu devirlerde sürekli çalışılmamalı.
  - **Türbin** (son geometri): modlar 8,0 / 13,8 / 16,7 / 18,9 / 33,1 / 46,3 kHz.
    - İlk tasarımda yanma odası 6'lı düzeni EO6 ile 2. kanat modunu %104 devirde kesiyordu.
    - 5'li düzene geçildi, ama göbek kalınlaşınca modlar kaydı ve EO5 payı −%7'ye düştü.
    - **Son seçim: 6'lı düzen** (6 buharlaştırıcı, 6 dış + 6 iç delik; EO6 payı +%23 / −%21) ve **NGV 21 → 23 kanat** (EO23 payı +%20 / −%14; EO21'de pay −%9 idi).
    - Tasarım devrinde tüm sabit uyarımlar ≥%10 uzakta.
- **Teknik resimler** ([drawings.ps1](drawings.ps1) → `cad_v2/resim/*.pdf`, `*.SLDDRW`)
  - 8 parça ve montaj; A3 sayfa, ön + uç + izometrik görünüş, standart ölçek, malzeme ve imalat notu.
  - Ölçü ve tolerans henüz yok; modelde ölçülendirilmiş eskiz bulunmuyor.
- **Bellek uyarısı**: Windows sayfa dosyası 2,8 GB, sanal bellek limiti 18,4 GB. SolidWorks açıkken iki ağır hesap aynı anda çalışınca limite yaklaşıldı. Çözüm: hesaplar sırayla ve SolidWorks kapalıyken çalıştırılıyor.

## 17. Rotor dinamiği, rulmanlar, Colab RANS paketi
- **Rotor dinamiği** ([rotordinamik.py](rotordinamik.py), [rotor_secenek.py](rotor_secenek.py), [rotor_secenekler.txt](rotor_secenekler.txt))
  - Model: Timoshenko kiriş sonlu elemanları, rijit diskler (jiroskopik etki dahil), izotropik rulman yayları; durum uzayında özdeğer çözümü.
  - İlk sürümde girdap yönü işareti ters çıktı (geri girdap modları ileri sanılıyordu). Hızla frekansı artan modlar kontrol edilerek düzeltildi.
  - **Mevcut tasarım** (düz Ø8 mil, rulmanlar 50/168 mm): gerçekçi rulman rijitliklerinde (1–3×10⁷ N/m) bükülme kritiği %88–111 devirde, yani **çalışma aralığında**.
  - **Seçilen tasarım**:
    - Rulmanlar rotorlara yaklaştırıldı: x = 49 ve 179,5 mm.
    - Mil: Ø8 muylular, rulmanlar arası **Ø20/Ø14 boru** (x 56–172).
    - Yataklar **O-halkalı** (k ≈ 1×10⁶ N/m).
    - Sonuç: rijit gövde kritikleri %20–21 devirde (marşta, rölantinin altında, sönümle geçilir). **Bükülme kritiği %160'ın üstünde.**
    - Sert yataklama (≥1×10⁷ N/m) kritikleri tekrar çalışma aralığına taşır, bu yüzden O-halka şart.
- **CAD v4** (0 girişim, toplam 2,50 kg):
  - Yeni kademeli boru mil.
  - Rulman yuvalı mil tüneli (iç çap Ø23, yuvalar Ø22).
  - Yeni parça `Rulmanlar`: 2 × 608 zarfı.
- **Rulmanlar** ([rulman.py](rulman.py), [rulman.txt](rulman.txt)):
  - 2 × 608 hibrit seramik açısal temaslı rulman, yay ön yükü 20 N.
  - n·dm = 1,55×10⁶: hibrit rulman şart ve katalog sınırının (~1,2×10⁶) üstünde. Model jetlerde yaygın bir değer, ama ömür kısalır.
  - Alternatif: 606 hibrit rulman (n·dm 1,19×10⁶). Ø6 muylu ister; mil ve rotor dinamiği yeniden kontrol edilmeli.
  - Net eksenel itki ~80 N öne doğru; çark arkasına labirent conta ve havalandırma deliğiyle ~40 N'a iner.
  - Katalog ömrü L10 ≈ 5.500 saat. Pratikte bakım aralığı yağlama ve sıcaklıkla sınırlı: 25–50 saat (yakıt + %5 yağ sisi).
- **Colab RANS paketi** (`colab/`): [kompresor_rans_colab.ipynb](colab/kompresor_rans_colab.ipynb) + `colab_paketi.zip`.
  - SU2 Linux sürümünü indirip kompresörü 3B RANS (SST) ile, kademeli olarak çözüyor.
  - Gövde duvarı mutlak çerçevede duran duvar olarak tanımlı (MARKER_SHROUD); ıraksarsa betik otomatik yedeğe geçiyor.
  - Yerel denemelerde duvar fonksiyonu ve hızlı devir rampası ıraksadı. Düşük CFL (0,3–3) ve 3000 iterasyonluk rampayla kararlı; 200 iterasyon doğrulandı.
  - Ağ dört yüzlü ve duvar fonksiyonu yok → verim yaklaşık çıkar (eğilim değeri).
  - Çalıştırmak için kullanıcının Colab oturumu gerekli.

### 17b. Colab RANS denemesi (sonuç: başarısız, ara verildi)
- Colab'a giriş yapıldı; SU2 8.6.0 Linux sürümü kuruldu, paket yüklendi.
- **İnce ağ** (3,8 milyon hücre): Colab'ın 2 çekirdeğinde ~30–40 saat sürerdi, durduruldu.
- **Kaba ağ** (317 bin hücre, SST): ~150. iterasyonda ıraksadı (NaN).
- **Yerel denemeler:**
  - Spalart-Allmaras modeli: ~400. iterasyonda ıraksadı.
  - Yakınsamış Euler çözümünden başlatılan RANS (600 bin hücre, SA): ~250. iterasyonda ıraksadı.
- **Sonuç:** Dört yüzlü ağda dönen çerçeve RANS çözümü kararsız. Gerçek kompresör verimi için gerekenler:
  - kanat ve duvarlarda prizma sınır tabakası olan ya da yapısal (hexa) bir turbomakine ağı (TurboGrid, Autogrid veya gmsh ile özel blok yapısı),
  - daha güçlü bir makine.
- **Bu yapılana kadar:** Çevrimde η_c = 0,75 varsayımı geçerli. Euler sonucu (sayısal verim 0,85) ve küçük radyal kompresörlerin tipik verimi (0,70–0,78) bu varsayımla tutarlı.
- **Yan ürün:** [colab/cark_occ.py](colab/cark_occ.py), çarkı SolidWorks'ten bağımsız olarak gmsh ile üretiyor; hacim SolidWorks modeliyle %0,2 aynı.

### 17c. Yapısal hex ağ ile kompresör RANS'ı (yerelde, ıraksamadı)
- **Ağ** ([hex_kompresor.py](hex_kompresor.py), görüntüsü `cfd/kompresor_rans_hex/hex_ag.png`): doğrudan Python'da üretildi.
  - 507 bin altı yüzlü hücre, negatif hacim yok.
  - Tek kanal (30°, ana + ara kanat); kanat yüzeyleri, kanat ucu ve inducer kamburu ağ çizgisi.
  - Uç boşluğu çözüldü; duvara ilk hücre 10 µm (SST, duvar fonksiyonu yok).
  - Ağ üretimi 7 saniye.
- **Çözüm:** SU2 8.6, 10 çekirdek, ~1,3 s/iterasyon. Kademeler: devir rampası → arka basınç adımları → 2. mertebe; toplam ~10 bin iterasyon, ~4 saat.
- **Hız çizgisi (103 470 d/dk)**:

  | Çıkış statik basıncı | Debi (giriş/çıkış) | Toplam basınç oranı | İzentropik verim | Özgül iş | σ |
  |---|---|---|---|---|---|
  | 1,50 bar | 0,136 / 0,149 kg/s | 2,36 | 0,691 | 116,8 kJ/kg | 0,83 |
  | 1,35 bar | 0,154 / 0,173 kg/s | 2,24 | 0,688 | 109,2 kJ/kg | 0,86 |
  | 1,20 bar | 0,230 / 0,214 kg/s | 2,25 | 0,695 | 108,8 kJ/kg | 0,88 |
  | Meanline tasarımı | 0,2525 kg/s | 2,54–2,61 | 0,75 (varsayım) | 117,8–122 kJ/kg | 0,92 |

- **Güvenilirlik:** Çözüm tam yakınsamadı. Giriş ve çıkış debisi %7–10 farklı, CFL en alt sınıra (0,5) indi; akış muhtemelen zamana bağlı. Ama verim üç noktada da **0,69 ± 0,01** çıktı, bu yüzden verim sonucu tutarlı.
- **Bulgular:**
  - Gerçek verim varsayılandan ~6 puan düşük: **η_c ≈ 0,69**.
  - Kayma faktörü σ ≈ 0,88 (Stanitz 0,92), yani çark işi %7–10 düşük.
  - Olası ana kayıp kaynağı, CAD'deki büyük uç boşluğu: girişte 0,5 mm, çıkışta ~1,1 mm (kanat yüksekliği 5,5 mm'nin %20'si).
- **Çevrime etkisi** (cycle.py, 0,2525 kg/s, TIT 1000 K, aynı devir):
  - η_c 0,69 ile basınç oranı 2,38'e iner; itki **100 → 90 N**, özgül yakıt tüketimi 165 → 184 g/(N·h).
  - 100 N'a dönmek için TIT ~1070 K gerekir. Ya da uç boşluğu 0,3–0,4 mm'ye düşürülerek verim geri kazanılır (tercih edilen).
- **Öneri:** Gövdenin çarka bakan yüzü ~0,7 mm içeri alınmalı (çıkış boşluğu 1,1 → 0,4 mm). Ardından aynı script ile RANS tekrarlanmalı. → **Yapıldı, bkz. 17d.**

### 17d. Uç boşluğu düzeltmesi (model jet v5)
- **CAD** ([build_turbojet.ps1](build_turbojet.ps1)):
  - Gövdenin orta çizgisi kanat ucu çizgisinin 1,4 mm dışına ofsetlendi. İç yüzey ile kanat ucu arası artık her yerde **0,4 mm** (önce 0,5–1,1 mm).
  - Gövdenin ön difüzör duvarı x = 34,8 → 35,1 mm. Kanatlı difüzör genişliği 6,7 → **6,4 mm** (kanatlar x 35,15–41,55).
  - Montaj yeniden kuruldu: girişim 0, toplam kütle 2,504 kg.
  - STEP dosyaları (`cad_v2/step`) ve A3 PDF resimler (`cad_v2/resim`) yenilendi.
- **Difüzör kontrolü** (meanline): daralma nedeniyle giriş akış açısı 72,7° → 71,9° (insidans 0,8°), Cp 0,766 → 0,756. Kanat açılarını değiştirmeye gerek yok.
- **RANS** (aynı hex ağ ve ayarlar, `cfd/kompresor_rans_hex_v5`; eski geometri `GOVDE_SURUM=v4` ile seçilebilir):

  | Çıkış statik basıncı | Debi (giriş/çıkış) | Toplam basınç oranı | İzentropik verim | Özgül iş | σ |
  |---|---|---|---|---|---|
  | 1,35 bar | 0,214 / 0,209 kg/s | 2,46 | 0,722 | 117,7 kJ/kg | 0,87 |
  | 1,20 bar | 0,213 / 0,229 kg/s | 2,47 | 0,740 | 115,4 kJ/kg | 0,90 |
  | Eski gövde, 1,20 bar | 0,230 / 0,214 kg/s | 2,25 | 0,695 | 108,8 kJ/kg | 0,88 |

- **Sonuç:**
  - Verim **0,69 → ~0,73**, basınç oranı 2,25 → 2,47.
  - 1,35 bar'da debi 0,15 → 0,21 kg/s; giriş/çıkış debisi farkı %2'ye indi, yani akış daha düzenli.
- **Çevrime etkisi** (0,2525 kg/s, aynı çark işi):
  - η_c = 0,73 ile PR 2,49; TIT 1000 K'de itki **97 N**, özgül yakıt tüketimi 170 g/(N·h).
  - 100 N için TIT **~1025 K** yeterli (eski gövdeyle 1075 K gerekiyordu).
  - Türbin güvenlik katsayıları 1000 K'de 1,3–2,0'dı; 1025 K'de yaklaşık %5–8 azalır.
  - Alternatif: TIT 1000 K'de tutulup 97 N kabul edilir.
- **0,4 mm boşluk çalışma sırasında yeterli mi?** Kaba hesap (radyal kapanma):

  | Etken | Kapanma |
  |---|---|
  | Çark merkezkaç büyümesi (FEA, `fea/fea_carki.txt`) | 0,045 mm |
  | Isıl fark (çark 7075 ~+100 K, gövde 304 daha az ısınır) | ~0,02 mm |
  | 608 rulman radyal boşluğu | ~0,02 mm |
  | O-halka yataklı rotorun yörüngesi (G2.5 balans, kritik hız geçişi) | ~0,05 mm |
  | **Toplam** | **~0,14 mm** |

  Yaklaşık 0,25 mm pay kalır. Eksenel konum ön rulmandan ~8 mm mesafede, ısıl uzama ihmal edilebilir. İlk çalıştırmada sürtme izine bakılmalı.
- **Not:** `colab/` paketi eski gövdeyi kullanıyor ve artık geçersiz. Yerel hex çözümü onun yerini aldı.


## 19. Prototip değerlendirmesi ve imalat modeli v5
- **Değerlendirme raporu** (`prototip_degerlendirme.html`, artifact Rev A → Rev B). Rev A'da bulunanlar:
  - 8 engelleyici madde: tek parça gövde monte edilemiyor, stator bağlantısız, tork elemanı yok, çark deliği GK 1,3, O-halka yuvası yok, yardımcı sistem yok, ölçüsüz resim, uç boşluğu zinciri tanımsız.
  - 6 önemli madde.
- **CAD v5** ([build_turbojet_v5.ps1](build_turbojet_v5.ps1) → `cad_v5/`): 19 parça, girişim 0, **1,78 kg** (v4: 2,50 kg).
  - Gövde üçe bölündü: talaşlı Al kompresör kapağı, 0,8 mm AISI 321 dış gövde, nozul.
  - Difüzör ayrı Al parça; 4 bağlantı kolu kapak manşonuna merkezlenir.
  - Tünel AISI 321; O-halka kanalları, DIN 472 segman kanalları, ön pilot.
  - Rotor yığını: mil uçlarında M8×0,75, burun somunu (spinner), arka somun (Inconel 718), ön ayar pulu, arka ara burç.
  - Çark arka göbeği x 45 → 50; ön rulman x 50,5–57,5.
  - NGV'ye türbin örtü halkası entegre.
  - Yanma odası Hastelloy X, iç gömlek r 18, arka uçları NGV soketlerine dudakla kayar geçme, 96 × Ø1,9 soğutma deliği.
  - Yakıt halkası + 6 iğne, yağ hatları (210°), kızdırma bujisi, 3 konum pimi, EGT deliği, montaj flanşı.
  - Yeni sw_lib fonksiyonları: `Axial-Holes`, `Tube-Ang` (açılı boru/delik; açılı düzlem a ve a+180° yönlerini içerir, test edildi).
- **Montaj sırası** kontrol edildi (12 adım). Bu sırada üç sorun bulunup giderildi:
  - Yanma odası iç gömleği tünel flanşından geçmiyordu.
  - Boru hatları dış gövdenin takılmasını engelliyordu.
  - Difüzör vida başları çarkla çakışıyordu; vidalar arkadan takılacak şekilde değişti.
- **Analizler**:
  - Çark FEA (`fea/fea_carki_v5.txt`): delik tepe gerilmesi 397 → 261 MPa. Akmaya GK 1,93; %110 devirde 1,59; %120 devirde 1,34.
  - Campbell (`fea/campbell_carki_v5.txt`): 6 kollu difüzörde EO6 × mod 2 tam %100 devirdeydi → **4 kol** seçildi. EO17 × mod 3 artık %62 devirde → **rölanti %67** (69 300 d/dk). %59–65 ve %74–84 devirde sürekli çalışılmaz.
  - Rotordinamik (rulmanlar x 54 / 179,5): k 0,5–3×10⁶ N/m aralığında rijit gövde kritikleri %14–35, bükülme kritiği %125–128. Dolu milde %106'ya iniyor, bu yüzden boru mil (EB kaynaklı) şart.
  - [imalat_hesaplari.py](imalat_hesaplari.py) → `imalat_hesaplari.txt`:
    - Sıkma kuvveti 4 000 N (somun torku 6,4 N·m); ısınınca ön yük +550 N.
    - O-halka 22×1 FKM, %15 sıkıştırma.
    - Uç boşluğu zinciri ±0,18 mm → ayar pulu ile 0,40 ± 0,03 mm.
    - Balans G2.5: çark ≤ 0,026 g·mm.
    - Soğutma havası %15.
- **İmalat resimleri** ([imalat_resimleri.py](imalat_resimleri.py) → `cad_v5/imalat/TJ-100_imalat_resimleri.pdf`): 20 sayfa A3.
  - Parça listesi ve montaj sırası.
  - Her parça için yarım kesit + koordinat tablosu (ISO 129 tablolu ölçülendirme) ve uzun parçalarda detay görünüşleri.
  - Delik tablosu, kritik toleranslar, malzeme/yöntem/muayene notları.
  - Geometri doğrudan CAD betiğinden okunuyor.

## 20. Son kontrol turu (v5b, rapor Rev C)
- **NGV hiç CFD'lenmemişti; büyük hata bulundu.** Boğaz hesabı ([turbin_bogaz.py](turbin_bogaz.py)) o/s = 0,58 verdi (hedef ~0,43).
  - 2B RANS (cascade.py `KAFES_NGV` modu): 5,2 mm kord, 23 kanat ve 66,3° metal açısıyla akış **52,5°** çıkıyor (hedef 64,3°), debi +%36.
  - Kord denemeleri: 7 mm'de 58,0°, 8 mm'de 59,6°.
  - **Yeni NGV**: kord 8,0 mm, burulmalı metal açıları göbek/orta/uç 70/71/73°. Akış 65,1/64,6/64,4°, kapasite −%1,4, Y 0,05–0,08 (`cfd/ngv_kafes_*`).
  - NGV 3 mm öne alındı (kanat x 177,6–185,6); soketler x 173–177, yanma odası arka uçları 3 mm kısaldı.
- **Türbin Campbell, son stator düzeniyle** (`fea/campbell_turbin_v5.txt`): 12'li iç soğutma delikleri EO12 ile mod 2'yi %66 devirde (rölanti) kesiyordu → **22 × Ø1,4**. Tüm sabit uyarımlar tasarım devrinde ≥ %12 uzakta.
- **Rotor kapasitesi**: kesit CFD'lerinin açıklık boyunca toplamı gerekenin ~%2 altında; kabul edildi.
- **Tasarım dışı model η_c = 0,73 ile** (eski sonuç `offdesign_sonuclar_eta075.txt`):
  - 1000 K'de 99,8 N, TSFC 166 g/(N·h).
  - Rölanti %67'de 34 N, surge payı ~%18.
- **Yanma odası** iç yarıçapla (r 18) yeniden boyutlandırıldı; delik çapları ±%2 değişti, mevcut düzen geçerli.
- CAD (girişim 0, 1,80 kg), STEP ve imalat resimleri güncellendi.

---

## Durum ve kalan işler (model jet)
**İmalat paketi hazır** (CAD v5 + STEP + ölçülü resimler + hesaplar). Kalanlar bilgisayarda yapılamayan işler:

1. **Mühendis onayı ve tedarik**: resimlerin imzalanması; türbin döküm firması (713C + HIP) ya da 718'den 5 eksen; 608 hibrit P4 rulmanlar; ECU, pompa, kızdırma bujisi, propan seti.
2. **Üretim sonrası doğrulama**: CMM ölçümü, penetrant/röntgen, çark ve türbin spin testi (%120), O-halka rijitlik ölçümü, uç boşluğu ayarı, montajlı rotor balansı.
3. **İlk çalıştırma programı**: soğuk dönme → ateşleme → rölanti %67 → kademeli %100 (yasak bantlar ECU'da).
4. **İsteğe bağlı analizler**: 3B türbin (NGV + rotor) CFD'si, kompresör URANS, yanma CFD'si (daha güçlü makine gerekir).

## Dosya haritası
| Dosya / klasör | İçerik |
|---|---|
| `cycle.py`, `wu_cycle.py`, `meanline.py` | 0D çevrim ve 1D meanline tasarımı |
| `cascade.py`, `compressor_cfd.py`, `diffuser_cfd.py` | CFD ön ve son işlem betikleri |
| `fem_rotor.py`, `fea/` | Dönen parça mukavemet analizi ve sonuçları |
| `yanma.py`, `yanma_tasarim.txt` | Yanma odası ön tasarımı |
| `offdesign.py`, `offdesign_*.png/txt` | Tasarım dışı çalışma, çalışma çizgisi, rölanti |
| `compressor_lowspeed.py` | Kompresör %70 devir hız eğrisi (CFD) |
| `sw_lib.ps1`, `build_turbojet.ps1`, `build_wu.ps1` | SolidWorks modelleme |
| `build_turbojet_v1.ps1` | Model jetin ilk sürümü (yedek) |
| `snap_views.ps1`, `export_step.ps1`, `check_assembly.ps1` | Görsel alma, STEP dışa aktarma, girişim kontrolü |
| `cad/`, `cad_v2/`, `cad_wu/` | Model jet v1, model jet v2, Whittle WU parça/montaj/görsel/STEP dosyaları |
| `cfd/turbin_kafes*/`, `cfd/kompresor_euler/` | CFD ağları, ayar dosyaları, sonuçlar (ParaView için `.vtu`) |
| `tools/su2/` | SU2 çözücüsü |
| `meanline_sonuclar.txt`, `cfd_sinir_kosullari.json`, `ucgen_*.svg` | Meanline çıktıları |

## Kaynaklar (Whittle WU)
- [Power Jets WU — Wikipedia](https://en.wikipedia.org/wiki/Power_Jets_WU)
- [This Day in Aviation: Power Jets W.U.](https://www.thisdayinaviation.com/tag/power-jets-w-u/)
- [Cambridge Üniversitesi: Whittle](https://www-g.eng.cam.ac.uk/millennium/achievements/whittle/whitt-r.htm)
- [Smithsonian NASM: Whittle W.1X](https://www.si.edu/object/nasm_A19500082000)
