"""GitHub paylaşımı için temiz depo klasörü üretir -> github_paketi/tj100-model-turbojet/

Dahil: betikler (*.py, *.ps1), sonuç metinleri ve görseller, CAD v5 (SolidWorks + STEP + imalat PDF'i),
Whittle WU ve önceki sürümlerin STEP/görselleri, CFD/FEA sonuç özetleri ve ayar dosyaları.
Hariç: CFD ham verisi (ağlar, restart, vtu ~2 GB), SU2 programı (tools/), SolidWorks geçici dosyaları,
oturuma özgü bilgiler (yerel klasör yolu, bağlantı/oturum notları).
Kullanım: py -X utf8 github_paketle.py
"""
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
DST = os.path.join(HERE, "github_paketi", "tj100-model-turbojet")
MAX_MB = 20.0

KOK_UZANTI = {".py", ".ps1", ".txt", ".png", ".svg", ".json", ".html"}
KOK_HARIC = {"offdesign_sonuclar_eta075.txt", "prototip_degerlendirme.html"}   # depo İngilizce: Türkçe rapor yerine design_review.html
HARIC_DOSYA = {"TJ-100_imalat_resimleri.pdf"}
KLASOR_KURAL = {
    "cad_v5": {".sldprt", ".sldasm", ".step", ".png", ".pdf", ".txt"},
    "cad_v2": {".step", ".png", ".pdf"},
    "cad_wu": {".step", ".png", ".pdf"},
    "cad": {".png", ".step"},
    "fea": {".txt", ".png"},
    "cfd": {".txt", ".png", ".cfg"},
    "colab": {".py", ".ipynb"},
}


def kopyala(src, rel):
    d = os.path.join(DST, rel)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    shutil.copy2(src, d)


def temiz_ozet():
    s = open(os.path.join(HERE, "CALISMA_OZETI.md"), encoding="utf-8").read()
    s = re.sub(r"Tarih: (.*?) · Klasör: `[^`]*`", r"Tarih: \1", s)
    s = re.sub(r"\n## 18\. Bilgisayar kaynaklarının yönetimi.*?(?=\n---|\n## )", "\n", s, flags=re.S)
    s = s.replace(" (girişi kullanıcı yaptı)", "")
    s = re.sub(r"\n- Kullanıcı SolidWorks lisans penceresini kendisi tamamladı\.", "", s)
    s = re.sub(r"\n- Google Colab \(50 kredi\).*", "", s)
    return s


def main():
    os.makedirs(DST, exist_ok=True)
    for f in os.listdir(DST):                     # .git korunur (depo geçmişi), geri kalan her şey yeniden üretilir
        if f == ".git":
            continue
        p = os.path.join(DST, f)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    n, toplam, atlanan = 0, 0, []
    for f in sorted(os.listdir(HERE)):
        p = os.path.join(HERE, f)
        if os.path.isfile(p) and os.path.splitext(f)[1].lower() in KOK_UZANTI and f not in KOK_HARIC:
            kopyala(p, f); n += 1; toplam += os.path.getsize(p)
    for kl, uz in KLASOR_KURAL.items():
        for kok, _, dosyalar in os.walk(os.path.join(HERE, kl)):
            for f in dosyalar:
                p = os.path.join(kok, f)
                rel = os.path.relpath(p, HERE)
                if f.startswith("~$") or f in HARIC_DOSYA or f.startswith("onizleme_") or os.path.splitext(f)[1].lower() not in uz:
                    continue
                mb = os.path.getsize(p) / 2 ** 20
                if mb > MAX_MB:
                    atlanan.append(f"{rel} ({mb:.0f} MB)"); continue
                kopyala(p, rel); n += 1; toplam += os.path.getsize(p)
    sab = os.path.join(HERE, "github_sablon")
    for f in ("WORK_SUMMARY.md", "design_review.html"):
        shutil.copy2(os.path.join(sab, f), os.path.join(DST, f))
    shutil.copy2(os.path.join(sab, "README.md"), os.path.join(DST, "README.md"))
    shutil.copy2(os.path.join(sab, "gitignore.txt"), os.path.join(DST, ".gitignore"))
    for f in os.listdir(sab):
        if f.upper().startswith("LICENSE"):
            shutil.copy2(os.path.join(sab, f), os.path.join(DST, "LICENSE"))
    print(f"{n} dosya, {toplam/2**20:.1f} MB -> {DST}")
    if atlanan:
        print("boyut sınırı nedeniyle atlanan:", *atlanan, sep="\n  ")


if __name__ == "__main__":
    main()
