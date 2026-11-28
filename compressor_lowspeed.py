"""Compressor impeller 70 % speed (idle region) speed line — 3D Euler, SU2.

Starts from the converged solution at 103 470 rpm; the speed is ramped down to 70 % with RAMP_MOTION_FRAME, then
the outlet static pressure is raised step by step. Mass flow and pressure ratio (compressor_cfd.post) are recorded
at every step; when the solution diverges (the flow collapses) the stall/surge region is assumed to be reached.
Usage: py -X utf8 compressor_lowspeed.py -> cfd/compressor_euler_72429/speed_line.txt
"""
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")
SOURCE = os.path.join(HERE, "cfd", "compressor_euler_103470")
N = 72429                          # 70 %
CASE = os.path.join(HERE, "cfd", f"compressor_euler_{N}")
OMEGA0, OMEGA = 2 * math.pi * 103470 / 60, 2 * math.pi * N / 60
# (name, outlet static pressure Pa, iterations, speed ramp?)
STEPS = [("a", 1.10e5, 1500, True), ("b", 1.20e5, 700, False), ("c", 1.28e5, 700, False),
         ("d", 1.35e5, 700, False), ("e", 1.42e5, 700, False), ("f", 1.50e5, 700, False)]


def write_config(name, p, it, ramp):
    s = open(os.path.join(SOURCE, "compressor_s8.cfg")).read()
    s = re.sub(r"ROTATION_RATE=.*", f"ROTATION_RATE= {OMEGA:.3f} 0.0 0.0", s)
    s = re.sub(r"MARKER_OUTLET=.*", f"MARKER_OUTLET= ( outlet, {p:.1f} )", s)
    s = re.sub(r"(?m)^ITER= \d+", f"ITER= {it}", s)     # do not touch LINEAR_SOLVER_ITER
    s = re.sub(r"RAMP_MUSCL.*\n", "", s)
    if ramp:
        s = s.replace("RESTART_SOL= YES", "RESTART_SOL= YES\nRAMP_MOTION_FRAME= YES\n"
                      f"RAMP_MOTION_FRAME_COEFF= ( {OMEGA0:.3f}, 20.0, 1000.0 )")
    open(os.path.join(CASE, f"k_{name}.cfg"), "w", encoding="ascii").write(s)


def main():
    os.makedirs(CASE, exist_ok=True)
    for f in ("compressor.su2", "restart.dat"):
        shutil.copy(os.path.join(SOURCE, f), os.path.join(CASE, f))
    n = max(1, (os.cpu_count() or 2) - 1)
    env = dict(os.environ, COMP_N=str(N))
    summary = open(os.path.join(CASE, "speed_line.txt"), "w", encoding="utf-8")
    for name, p, it, ramp in STEPS:
        write_config(name, p, it, ramp)
        with open(os.path.join(CASE, f"log_{name}.txt"), "w", encoding="utf-8") as log:
            r = subprocess.run([SU2, "-t", str(n), f"k_{name}.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            summary.write(f"{name}: p_out {p/1e5:.2f} bar -> DIVERGED (flow collapsed: stall/surge region)\n"); summary.flush()
            print(f"{name}: {p/1e5:.2f} bar diverged", flush=True)
            break
        out = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "compressor_cfd.py"), "post"], env=env,
                             capture_output=True, text=True, encoding="utf-8")
        lines = [l for l in out.stdout.splitlines() if "Mass flow" in l or "pressure ratio" in l or "Slip" in l]
        summary.write(f"{name}: p_out {p/1e5:.2f} bar\n" + "\n".join(lines) + "\n"); summary.flush()
        shutil.copy(os.path.join(CASE, "restart.dat"), os.path.join(CASE, f"restart_{name}.dat"))
        print(f"{name}: {p/1e5:.2f} bar done", flush=True)
    summary.close()


if __name__ == "__main__":
    main()
