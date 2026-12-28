"""A környezet előkészítése (a meres/kornyezet.bat hívja a gépen telepített Pythonnal).

Létrehozza a program mappájában a .venv virtuális környezetet, és telepíti a
függőségeket: alapértelmezés szerint a mérőcsomagét (requirements-meres.txt), az
Inditas.bat-ból hívva a teljes programét (requirements.txt). A félbemaradt vagy sérült
.venv mappát rákérdezés után újra létrehozza. Ügyféladatot nem küld sehová; a csomagokat
a Python hivatalos csomagtárából (PyPI) tölti le.
"""
import shutil
import subprocess
import sys
import venv
from pathlib import Path

GYOKER = Path(__file__).resolve().parent.parent
MIN_VERZIO = (3, 11)  # a rögzített csomagverziók (streamlit, pandas, pymupdf) legalább ezt kérik


def ep(python: Path) -> bool:
    """Elindul-e a környezet Pythonja, elég új-e, és van-e benne pip?"""
    proba = f"import sys, pip; sys.exit(sys.version_info < {MIN_VERZIO})"
    try:
        return subprocess.run([str(python), "-c", proba], capture_output=True).returncode == 0
    except OSError:
        return False


def torlest_ker(cel: Path) -> bool:
    print(f"A program környezete hiányos vagy sérült (például megszakadt az első indítás):\n  {cel}")
    print("Ebben a mappában csak a letöltött programcsomagok vannak, ügyféladat nincs.")
    try:
        valasz = input("Törlöm, és újra létrehozom? (i/n) ")
    except EOFError:
        valasz = ""
    return valasz.strip().lower() in ("i", "igen")


def letrehoz(cel: Path) -> bool:
    """Ép .venv biztosítása. Hamis: a felhasználó nem kérte a törlést, vagy a művelet nem sikerült."""
    python = cel / "Scripts" / "python.exe"
    if ep(python):
        return True
    try:
        if cel.exists():
            if not torlest_ker(cel):
                print("\nA környezet változatlan maradt, a program így nem indítható.")
                return False
            shutil.rmtree(cel)
        print(f"1/2. Virtuális környezet létrehozása: {cel}")
        venv.create(cel, with_pip=True)
    except (OSError, subprocess.CalledProcessError) as hiba:
        print(f"\nHIBA: a környezet létrehozása nem sikerült ({hiba}).\n"
              "Zárja be a program többi ablakát, ellenőrizze, hogy a mappa írható-e, majd próbálja újra.")
        return False
    return True


def main() -> int:
    kovetelmenyek = sys.argv[1] if len(sys.argv) > 1 else "requirements-meres.txt"
    if sys.version_info < MIN_VERZIO:
        print(f"HIBA: a gépen lévő Python túl régi ({sys.version.split()[0]}). "
              f"Legalább {MIN_VERZIO[0]}.{MIN_VERZIO[1]} kell (python.org).")
        return 1
    print("A program előkészítése (1–5 perc, internetkapcsolat kell).\n")
    cel = GYOKER / ".venv"
    if not letrehoz(cel):
        return 1
    print(f"2/2. A szükséges csomagok telepítése ({kovetelmenyek}) ...")
    eredmeny = subprocess.run([str(cel / "Scripts" / "python.exe"), "-m", "pip", "install",
                               "--disable-pip-version-check", "-q", "-r", str(GYOKER / kovetelmenyek)])
    if eredmeny.returncode != 0:
        print("\nHIBA: a csomagok telepítése nem sikerült. Ellenőrizze az internetkapcsolatot, majd indítsa "
              "újra a programot. Ha a hiba ismétlődik, törölje a .venv mappát, és próbálja újra.")
        return 1
    print("\nAz előkészítés kész.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
