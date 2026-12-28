"""A PDF-kinyerés (TTNY-lekérdezés, cégkivonat) pontosságának mérése.

Két mód (mindkettő helyben fut, hálózatot nem használ):

1. Szintetikus minták – az eredményt a program maga számolja::

       .venv\\Scripts\\python.exe -m meres.kinyeres_pontossag

2. Valódi PDF – a program csak kiírja a kinyert mezőket egy CSV-táblázatba,
   amelyet a felhasználó kézzel pontoz (a „Helyes? (i/n)” oszlopban). A PDF
   típusát (TTNY vagy cégkivonat) a program felismeri::

       .venv\\Scripts\\python.exe -m meres.kinyeres_pontossag --pdf "C:\\...\\ttny.pdf" --csv eredmeny.csv

   A valódi PDF-ek tartalma így nem hagyja el a gépet.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from atvilagitas.kinyeres.cegkivonat import kinyer_cegkivonat
from atvilagitas.kinyeres.modellek import TtnyLekerdezes
from atvilagitas.kinyeres.ttny import kinyer_ttny
from meres.elvart import (cegkivonat_cegek, cegkivonat_pdf, elvart_cegkivonat, elvart_ttny, ttny_pdf,
                          ttny_ugyfelek)


@dataclass
class Osszevetes:
    mezo: str
    elvart: str | None
    kinyert: str | None
    helyes: bool


def _norm(s: str | None) -> str | None:
    return re.sub(r"\s+", " ", s).strip() if s is not None else None


def osszevet(kinyert: dict[str, str | None], elvart: dict[str, str],
             osszevetendo: dict[str, str | None] | None = None) -> list[Osszevetes]:
    """Mezőnkénti összevetés. Az elvárt mezők száma adja a nevezőt; a többletként
    kinyert, nem üres mezők (pl. egy nem létező tulajdonos) hibának számítanak.

    ``osszevetendo``: egyes mezőknél a kinyert érték helyett ezt vetjük össze
    (pl. az érdekeltség jellegénél a betűjelet).
    """
    osszevetendo = osszevetendo or {}
    ki = []
    tobblet = [m for m, v in kinyert.items() if m not in elvart and v is not None]
    for mezo in list(elvart) + tobblet:
        e = elvart.get(mezo)
        k = osszevetendo[mezo] if mezo in osszevetendo else kinyert.get(mezo)
        ki.append(Osszevetes(mezo, e, kinyert.get(mezo), e is not None and _norm(k) == _norm(e)))
    return ki


def osszevet_ttny(kinyert: TtnyLekerdezes, elvart: dict[str, str]) -> list[Osszevetes]:
    jelleg = {f"tulajdonos[{i}].erdekeltseg_jellege": t.jelleg_betujel
              for i, t in enumerate(kinyert.tulajdonosok, start=1)}
    return osszevet(kinyert.ertekek(), elvart, jelleg)


def _meres(cim: str, esetek: list[tuple[Path, list[Osszevetes]]]) -> tuple[int, int]:
    print(f"\n{cim}\n{'Minta-PDF':48} {'Helyes':>7} {'Összes':>7}")
    osszes_helyes = osszes = 0
    for pdf, eredmeny in esetek:
        helyes = sum(o.helyes for o in eredmeny)
        osszes_helyes += helyes
        osszes += len(eredmeny)
        print(f"{pdf.name:48} {helyes:7} {len(eredmeny):7}")
        for o in eredmeny:
            if not o.helyes:
                print(f"    HIBA {o.mezo}: elvárt „{o.elvart}”, kinyert „{o.kinyert}”")
    print(f"{'Összesen':48} {osszes_helyes:7} {osszes:7}  ({100 * osszes_helyes / osszes:.1f}%)")
    return osszes_helyes, osszes


def szintetikus_meres() -> int:
    ttny = [(ttny_pdf(u), osszevet_ttny(kinyer_ttny(ttny_pdf(u)), elvart_ttny(u))) for u in ttny_ugyfelek()]
    ck = [(cegkivonat_pdf(c), osszevet(kinyer_cegkivonat(cegkivonat_pdf(c)).ertekek(), elvart_cegkivonat(c)))
          for c in cegkivonat_cegek()]
    h1, o1 = _meres("TTNY-lekérdezések", ttny)
    h2, o2 = _meres("Cégkivonatok", ck)
    return 0 if (h1, h2) == (o1, o2) else 1


def tipus_felismerese(pdf: Path) -> str:
    """„cegkivonat” vagy „ttny” az első oldal szövege alapján."""
    with pymupdf.open(pdf) as doc:
        szoveg = doc[0].get_text()
    if "cégjegyzékszámú" in szoveg or "Cégkivonat" in szoveg:
        return "cegkivonat"
    if "Tényleges tulajdonosi" in szoveg:
        return "ttny"
    raise SystemExit("A PDF típusa nem ismerhető fel (sem cégkivonat, sem TTNY-lekérdezés).")


def valodi_pdf_tablazat(pdf: Path, csv_ut: Path) -> int:
    tipus = tipus_felismerese(pdf)
    adat = kinyer_cegkivonat(pdf) if tipus == "cegkivonat" else kinyer_ttny(pdf)
    with open(csv_ut, "w", newline="", encoding="utf-8-sig") as f:  # BOM: az Excel így jól nyitja meg
        w = csv.writer(f, delimiter=";")
        w.writerow(["Mező", "Kinyert érték", "Oldal", "Helyes? (i/n)", "Megjegyzés"])
        for mezo, m in adat.mezok().items():
            w.writerow([mezo, m.ertek if m else "", m.oldal if m else "", "", ""])
        for figy in adat.figyelmeztetesek:
            w.writerow(["FIGYELMEZTETÉS", figy, "", "", ""])
    print(f"{'Cégkivonat' if tipus == 'cegkivonat' else 'TTNY-lekérdezés'}: {len(adat.mezok())} mező kiírva: {csv_ut}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", type=Path, help="valódi TTNY-lekérdezés vagy cégkivonat (kézi pontozáshoz)")
    ap.add_argument("--csv", type=Path, default=Path("kinyeres_eredmeny.csv"), help="a kimeneti CSV-fájl")
    a = ap.parse_args(argv)
    if a.pdf:
        return valodi_pdf_tablazat(a.pdf, a.csv)
    return szintetikus_meres()


if __name__ == "__main__":
    sys.exit(main())
