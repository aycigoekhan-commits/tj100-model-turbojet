# TJ-100 — 100 N sınıfı model turbojet

Radyal kompresörlü, halkasal yanma odalı, tek kademe eksenel türbinli bir model turbojetin sıfırdan tasarımı:
0D çevrim → 1D meanline → CFD (SU2) → FEA ve titreşim → rotor dinamiği → imalat modeli ve ölçülü resimler.
Ek olarak tarihî **Power Jets Whittle WU (1937)** motorunun bir rekonstrüksiyonu.

*English summary: open design of a 100 N class model turbojet (radial compressor, annular combustor, single-stage
axial turbine), taken from cycle analysis through meanline design, SU2 CFD, in-house FEA/Campbell/rotordynamics to a
manufacturing CAD model with dimensioned drawings. Documentation is in Turkish.*

![Motor](cad_v5/v5_1_dis.png)

> **Durum:** Tasarım ve imalat paketi tamam; **motor üretilmedi ve test edilmedi.** Bütün sonuçlar hesap ve
> simülasyondur. Gerçek bir turbojet 100 000 d/dk üzerinde döner; rotor patlaması ve yangın ciddi yaralanma
> riski taşır. İmalattan önce resimlerin yetkin bir makine mühendisi tarafından onaylanması, çark ve türbinin
> spin testinden geçirilmesi ve motorun korumalı bir test sehpasında uzaktan çalıştırılması gerekir.
> Bu depo **olduğu gibi** paylaşılır; kullanımdan doğan sorumluluk kullanıcıya aittir.

## Ana değerler (tasarım noktası)

| Büyüklük | Değer | Kaynak |
|---|---|---|
| İtki | ≈ 100 N (1000 K türbin giriş sıcaklığında) | tasarım dışı eşleştirme, η_c 0,73 |
| Devir | 103 470 d/dk | meanline + 3B Euler (kayma faktörü) |
| Hava debisi | 0,2525 kg/s | çevrim |
| Kompresör basınç oranı / verimi | 2,47 / ≈ 0,73 | yapısal hex RANS (SU2, k-ω SST) |
| Özgül yakıt tüketimi | 166 g/(N·h) | tasarım dışı model |
| Rölanti | %67 (≈ 34 N), surge payı ≈ %18 | tasarım dışı + Campbell |
| Kütle | 1,80 kg (19 parça) | SolidWorks |
| Çark / türbin akmaya güvenlik katsayısı | 1,93 / 1,48 (termal dahil) | kendi FEA çözücümüz |
| Bükülme kritik devri | %126 | Timoshenko kiriş rotor modeli |

## Depo yapısı

| Yol | İçerik |
|---|---|
| [`CALISMA_OZETI.md`](CALISMA_OZETI.md) | Bütün çalışmanın adım adım kaydı (en kapsamlı belge) |
| [`prototip_degerlendirme.html`](prototip_degerlendirme.html) | İmalata hazırlık değerlendirmesi (Rev C) |
| [`cad_v5/`](cad_v5) | **Güncel imalat modeli**: SolidWorks parçaları + montaj, `step/` (STEP AP214), `imalat/TJ-100_imalat_resimleri.pdf` (20 sayfa A3) |
| `cad_v2/`, `cad/` | Önceki sürümlerin STEP ve görselleri |
| `cad_wu/` | Whittle WU rekonstrüksiyonu (STEP, görseller) |
| `cfd/` | CFD sonuç özetleri, ayar dosyaları ve görseller (ham ağ/çözüm dosyaları dahil değil) |
| `fea/` | Gerilme ve Campbell sonuçları |
| `colab/` | Google Colab RANS denemesi (dört yüzlü ağ; sonuç vermedi, kayıt amaçlı) |

### Betikler

| Betik | Ne yapar |
|---|---|
| `cycle.py` | 0D Brayton çevrimi |
| `meanline.py` | Kompresör, kanatlı difüzör ve türbin meanline tasarımı |
| `compressor_cfd.py`, `compressor_lowspeed.py` | Çark 3B Euler (gmsh + SU2, dönen çerçeve) |
| `hex_kompresor.py` | Çark için yapısal hex ağ üreticisi + 3B RANS |
| `diffuser_cfd.py`, `cascade.py` | Difüzör, türbin rotoru ve NGV 2B RANS kafes analizleri |
| `turbin_bogaz.py` | NGV/rotor boğaz alanı ve kapasite kontrolü |
| `fem_rotor.py`, `campbell.py` | Dönen parça FEA (döngüsel simetri), modal analiz ve Campbell |
| `rotordinamik.py`, `rotor_secenek.py`, `rulman.py` | Rotor dinamiği, mil seçenekleri, rulman ömrü |
| `offdesign.py` | Motor eşleştirmesi, tasarım dışı performans |
| `yanma.py` | Yanma odası hava dağılımı ve delik boyutları |
| `imalat_hesaplari.py` | Rotor sıkma, O-halka, tolerans zinciri, balans |
| `imalat_resimleri.py` | CAD betiğinden ölçülü imalat resimleri (PDF) |
| `build_turbojet_v5.ps1` + `sw_lib.ps1` | SolidWorks COM otomasyonu ile CAD v5 (PowerShell) |
| `build_wu.ps1` | Whittle WU CAD |

## Yeniden çalıştırma

- **Python 3.11+**: `pip install numpy scipy matplotlib gmsh`
- **SU2 8.6.0** (CFD): [github.com/su2code/SU2/releases](https://github.com/su2code/SU2/releases) → `tools/su2/bin/SU2_CFD.exe`
  (depoya dahil değil).
- **SolidWorks** (CAD betikleri; 2027 Student ile denendi): `powershell -File build_turbojet_v5.ps1`
- Örnekler:
  ```
  python -X utf8 cycle.py
  python -X utf8 meanline.py
  python -X utf8 hex_kompresor.py mesh   # ardından: run, post
  python -X utf8 fem_rotor.py carki_v5
  python -X utf8 imalat_resimleri.py
  ```
- CFD koşuları saatler sürer (10 çekirdekte kompresör RANS ≈ 3–4 saat).

## Bilinen sınırlamalar

- NGV 2B kesitlerle tasarlandı; göbekte akış yerel olarak süpersonik. 3B akış yeniden dağılımı ilk testte
  itki ve egzoz sıcaklığıyla doğrulanmalı.
- Kompresör RANS'ı tam yakınsamadı (debi dengesi %2–7); verim üç çalışma noktasında 0,72–0,74 tutarlı.
- O-halka yatak rijitliği tahmini (0,5–2×10⁶ N/m); montajda ölçülmeli.
- Yanma CFD'si ve tam motor 3B CFD'si yapılmadı.

## Nasıl yapıldı

Tasarım, Claude (Anthropic) yapay zekâ asistanıyla birlikte yürütüldü. Hesaplar açık kaynak araçlarla
(SU2, gmsh, NumPy/SciPy) ve kendi yazılan çözücülerle yapıldı; CAD SolidWorks API'si üzerinden betiklerle üretildi.

## Lisans

[CC BY-NC-SA 4.0](LICENSE): atıf vererek paylaşılabilir ve uyarlanabilir, ticari kullanım yasak.
