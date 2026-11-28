"""Kompresör çarkı %70 devir (rölanti) hız eğrisi — 3B Euler, SU2.

103 470 rpm'de yakınsamış çözümden başlar; devir RAMP_MOTION_FRAME ile %70'e indirilir, ardından
çıkış statik basıncı adım adım artırılır. Her adımda debi ve basınç oranı (compressor_cfd.post) kaydedilir;
çözüm ıraksadığında (akış çöktüğünde) surge/stall bölgesine girildiği kabul edilir.
Kullanım: py -X utf8 compressor_lowspeed.py
"""
import math
import os
import re
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")
KAYNAK = os.path.join(HERE, "cfd", "kompresor_euler_103470")
N = 72429                          # %70
CASE = os.path.join(HERE, "cfd", f"kompresor_euler_{N}")
OMEGA0, OMEGA = 2 * math.pi * 103470 / 60, 2 * math.pi * N / 60
# (ad, çıkış statik basıncı Pa, iterasyon, devir rampası mı)
ADIMLAR = [("a", 1.10e5, 1500, True), ("b", 1.20e5, 700, False), ("c", 1.28e5, 700, False),
           ("d", 1.35e5, 700, False), ("e", 1.42e5, 700, False), ("f", 1.50e5, 700, False)]


def cfg_yaz(ad, p, it, ramp):
    s = open(os.path.join(KAYNAK, "kompresor_s8.cfg")).read()
    s = re.sub(r"ROTATION_RATE=.*", f"ROTATION_RATE= {OMEGA:.3f} 0.0 0.0", s)
    s = re.sub(r"MARKER_OUTLET=.*", f"MARKER_OUTLET= ( outlet, {p:.1f} )", s)
    s = re.sub(r"(?m)^ITER= \d+", f"ITER= {it}", s)     # LINEAR_SOLVER_ITER'e dokunma
    s = re.sub(r"RAMP_MUSCL.*\n", "", s)
    if ramp:
        s = s.replace("RESTART_SOL= YES", "RESTART_SOL= YES\nRAMP_MOTION_FRAME= YES\n"
                      f"RAMP_MOTION_FRAME_COEFF= ( {OMEGA0:.3f}, 20.0, 1000.0 )")
    open(os.path.join(CASE, f"k_{ad}.cfg"), "w", encoding="ascii").write(s)


def main():
    os.makedirs(CASE, exist_ok=True)
    for f in ("kompresor.su2", "restart.dat"):
        shutil.copy(os.path.join(KAYNAK, f), os.path.join(CASE, f))
    n = max(1, (os.cpu_count() or 2) - 1)
    env = dict(os.environ, KOMP_N=str(N))
    ozet = open(os.path.join(CASE, "hiz_egrisi.txt"), "w", encoding="utf-8")
    for ad, p, it, ramp in ADIMLAR:
        cfg_yaz(ad, p, it, ramp)
        with open(os.path.join(CASE, f"log_{ad}.txt"), "w", encoding="utf-8") as log:
            r = subprocess.run([SU2, "-t", str(n), f"k_{ad}.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            ozet.write(f"{ad}: p_cikis {p/1e5:.2f} bar -> IRAKSADI (akış çöktü: stall/surge bölgesi)\n"); ozet.flush()
            print(f"{ad}: {p/1e5:.2f} bar ıraksadı", flush=True)
            break
        out = subprocess.run(["py", "-X", "utf8", os.path.join(HERE, "compressor_cfd.py"), "post"], env=env,
                             capture_output=True, text=True, encoding="utf-8")
        sat = [l for l in out.stdout.splitlines() if "Debi" in l or "basınç oranı" in l or "Kayma" in l]
        ozet.write(f"{ad}: p_cikis {p/1e5:.2f} bar\n" + "\n".join(sat) + "\n"); ozet.flush()
        shutil.copy(os.path.join(CASE, "restart.dat"), os.path.join(CASE, f"restart_{ad}.dat"))
        print(f"{ad}: {p/1e5:.2f} bar tamam", flush=True)
    ozet.close()


if __name__ == "__main__":
    main()
