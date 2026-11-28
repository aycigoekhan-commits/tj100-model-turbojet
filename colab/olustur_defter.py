"""Colab defteri (kompresor_rans_colab.ipynb) ve yüklenecek paket (colab_paketi.zip) üretir."""
import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def md(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t}


def code(t):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t}


cells = [
    md("# Model jet v3 — kompresör çarkı 3B RANS (SU2)\n\n"
       "1. **Çalışma zamanı:** Çalışma zamanı → Çalışma zamanı türünü değiştir → *CPU, Yüksek RAM* (GPU gerekmez).\n"
       "2. Hücreleri sırayla çalıştırın; 2. hücre `colab_paketi.zip` dosyasını sorar (bu klasörde).\n"
       "3. Süre: ağ ~10–20 dk, çözüm 2 çekirdekte ~3–6 saat. Oturum kopabilir: sonuç klasörü Drive'a kaydedilir ve\n"
       "   `run r2` gibi bir kademeden devam edilebilir.\n\n"
       "Not: dört yüzlü ağ, duvar fonksiyonu yok → verim yaklaşık (eğilim). Yerelde 200 iterasyonla kararlılık denendi."),
    code("!apt-get -qq install -y libglu1-mesa libxcursor1 libxft2 libxinerama1 > /dev/null\n"
         "!pip -q install gmsh numpy scipy matplotlib\n"
         "import json, urllib.request, os, zipfile\n"
         "rel = json.load(urllib.request.urlopen('https://api.github.com/repos/su2code/SU2/releases/tags/v8.6.0'))\n"
         "asset = [a for a in rel['assets'] if 'linux64' in a['name'] and 'mpi' not in a['name']][0]\n"
         "print('SU2:', asset['name'])\n"
         "urllib.request.urlretrieve(asset['browser_download_url'], 'su2.zip')\n"
         "zipfile.ZipFile('su2.zip').extractall('su2')\n"
         "su2 = [os.path.join(r, f) for r, _, fs in os.walk('su2') for f in fs if f == 'SU2_CFD'][0]\n"
         "os.chmod(su2, 0o755); os.environ['SU2_BIN'] = os.path.abspath(su2)\n"
         "!$SU2_BIN --help | head -3"),
    code("from google.colab import files, drive\n"
         "up = files.upload()            # colab_paketi.zip seçin\n"
         "zipfile.ZipFile(next(iter(up))).extractall('is')\n"
         "os.chdir('is'); print(os.listdir('.'))\n"
         "drive.mount('/content/drive')  # sonuçları kalıcı saklamak için"),
    code("!python rans_kompresor.py mesh"),
    code("# Uzun sürer. Kopma olursa: !python rans_kompresor.py run r3   (son tamamlanan kademeden sonraki)\n"
         "!python rans_kompresor.py run\n"
         "!cp -r rans_kompresor /content/drive/MyDrive/turbojet_rans_kompresor"),
    code("!python rans_kompresor.py post\n"
         "!tail -n 30 rans_kompresor/log_r5.txt"),
    md("**Beklenen karşılaştırma:** Euler (yerel) basınç oranı 2.65 @ 1.65 bar çıkış; meanline η_c = 0.75 varsayımı.\n"
       "RANS sonucu *İzentropik verim* satırı gerçekçi kademe verimini (yaklaşık) verir; 0.75'ten belirgin düşükse\n"
       "çevrim (cycle.py, offdesign.py) bu değerle yeniden çalıştırılmalı."),
]
nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
with open(os.path.join(HERE, "kompresor_rans_colab.ipynb"), "w", encoding="utf-8") as fh:
    json.dump(nb, fh, ensure_ascii=False, indent=1)
with zipfile.ZipFile(os.path.join(HERE, "colab_paketi.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for f in ("rans_kompresor.py", "compressor_cfd.py", "cycle.py", "meanline.py", "Kompresor_Carki.step"):
        z.write(os.path.join(HERE, f), f)
print("defter ve paket hazır")
