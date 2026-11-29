"""Builds the clean repository folder for GitHub -> github_paketi/tj100-model-turbojet/ (the .git folder is kept)

Included: scripts (*.py, *.ps1), result texts and images, CAD v5 (SolidWorks + STEP + manufacturing drawing PDF),
STEP/images of the v4 layout model and of the Whittle WU, CFD/FEA result summaries and solver configs,
README / LICENSE / WORK_SUMMARY / design review from github_templates/.
Excluded: raw CFD data (meshes, restart files, vtu ~2 GB), the SU2 program (tools/), SolidWorks temporary files,
local working notes and the archive of the earlier Turkish-named files (_archive_tr/).
Usage: py -X utf8 package_for_github.py
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
DST = os.path.join(HERE, "github_paketi", "tj100-model-turbojet")
TEMPLATES = os.path.join(HERE, "github_templates")
MAX_MB = 20.0

ROOT_EXT = {".py", ".ps1", ".txt", ".png", ".svg", ".json"}
FOLDER_RULES = {
    "cad_v5": {".sldprt", ".sldasm", ".step", ".png", ".pdf", ".txt"},
    "cad_v2": {".step", ".png"},
    "cad_wu": {".step", ".png"},
    "fea": {".txt", ".png"},
    "cfd": {".txt", ".png", ".cfg"},
    "print_v5": {".stl", ".txt", ".json", ".html", ".mp4", ".gif"},
}


def copy(src, rel):
    d = os.path.join(DST, rel)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    shutil.copy2(src, d)


def main():
    os.makedirs(DST, exist_ok=True)
    for f in os.listdir(DST):                     # .git is kept (repository history), everything else is rebuilt
        if f == ".git":
            continue
        p = os.path.join(DST, f)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    n, total, skipped = 0, 0, []
    for f in sorted(os.listdir(HERE)):
        p = os.path.join(HERE, f)
        if os.path.isfile(p) and os.path.splitext(f)[1].lower() in ROOT_EXT:
            copy(p, f); n += 1; total += os.path.getsize(p)
    for folder, ext in FOLDER_RULES.items():
        for base, _, files in os.walk(os.path.join(HERE, folder)):
            for f in files:
                p = os.path.join(base, f)
                rel = os.path.relpath(p, HERE)
                if f.startswith("~$") or f.startswith("preview_") or os.path.splitext(f)[1].lower() not in ext:
                    continue
                mb = os.path.getsize(p) / 2 ** 20
                if mb > MAX_MB:
                    skipped.append(f"{rel} ({mb:.0f} MB)"); continue
                copy(p, rel); n += 1; total += os.path.getsize(p)
    for f in ("README.md", "WORK_SUMMARY.md", "design_review.html", "LICENSE"):
        shutil.copy2(os.path.join(TEMPLATES, f), os.path.join(DST, f))
    shutil.copy2(os.path.join(TEMPLATES, "gitignore.txt"), os.path.join(DST, ".gitignore"))
    print(f"{n} files, {total/2**20:.1f} MB -> {DST}")
    if skipped:
        print("skipped because of the size limit:", *skipped, sep="\n  ")


if __name__ == "__main__":
    main()
