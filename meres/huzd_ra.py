"""A Meres_PDF.bat által indított mérés: a ráhúzott PDF-ekből pontozólapot készít.

Minden PDF mellé (ugyanabba a mappába) egy „<név>_pontozolap.xlsx” fájl kerül.
Meglévő fájlt nem ír felül. A program hálózatot nem használ.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from meres.kinyeres_pontossag import tipus_felismerese
from meres import szerkezet
from meres.pontozolap import TIPUSNEV, pontozolap

GYOKER = Path(__file__).resolve().parent.parent
MINTAK = GYOKER / "tesztadatok"


def tiltott_hely(pdf: Path) -> str | None:
    """Ha a PDF olyan helyen van, ahol valós adat nem lehet, a hiba szövegét adja vissza."""
    pdf = pdf.resolve()
    if MINTAK in pdf.parents:
        return None  # a szintetikus minták helye
    if GYOKER in pdf.parents:
        return "a PDF a program mappájában van. A valódi PDF-eket tárolja külön mappában."
    return None


def kimeneti_ut(pdf: Path, utotag: str = "pontozolap", kiterjesztes: str = ".xlsx") -> Path:
    """<név>_<utótag><kiterjesztés> a PDF mellett; ha már létezik, sorszámmal (_2, _3, …)."""
    ut = pdf.with_name(f"{pdf.stem}_{utotag}{kiterjesztes}")
    n = 2
    while ut.exists():
        ut = pdf.with_name(f"{pdf.stem}_{utotag}_{n}{kiterjesztes}")
        n += 1
    return ut


def szerkezet_ut(pdf: Path) -> Path:
    """szerkezet_<dátum>_<idő>.txt a PDF mellett – a PDF nevét szándékosan nem használjuk.

    A PDF neve gyakran tartalmazza az ügyfél nevét vagy cégjegyzékszámát; a
    szerkezetleírást viszont továbbadásra szánjuk, így a neve nem árulhat el adatot.
    """
    alap = f"szerkezet_{datetime.now():%Y%m%d_%H%M%S}"
    ut, n = pdf.with_name(f"{alap}.txt"), 2
    while ut.exists():
        ut, n = pdf.with_name(f"{alap}_{n}.txt"), n + 1
    return ut


def feldolgoz_szerkezet(pdf: Path) -> Path | None:
    """Maszkolt szerkezetleírás (szerkezet_<dátum>_<idő>.txt) a PDF mellé."""
    print(f"\n» {pdf.name}")
    if not pdf.is_file() or pdf.suffix.lower() != ".pdf":
        print("  HIBA: ez nem PDF-fájl.")
        return None
    if (ok := tiltott_hely(pdf)) is not None:
        print(f"  NEM DOLGOZOM FEL: {ok}")
        return None
    ut = szerkezet_ut(pdf)
    try:
        szerkezet.mentes(pdf, ut)
    except Exception as e:
        print(f"  HIBA a feldolgozás közben: {type(e).__name__}: {e}")
        return None
    print(f"  Szerkezetleírás: {ut}")
    return ut


def feldolgoz(pdf: Path) -> Path | None:
    print(f"\n» {pdf.name}")
    if not pdf.is_file() or pdf.suffix.lower() != ".pdf":
        print("  HIBA: ez nem PDF-fájl.")
        return None
    if (ok := tiltott_hely(pdf)) is not None:
        print(f"  NEM DOLGOZOM FEL: {ok}")
        return None
    try:
        tipus = tipus_felismerese(pdf)
    except SystemExit as e:
        print(f"  HIBA: {e}")
        return None
    ut = kimeneti_ut(pdf)
    try:
        mezok, figy = pontozolap(pdf, ut, tipus)
    except Exception as e:  # a felhasználónak érthető üzenet, a részletekkel
        print(f"  HIBA a feldolgozás közben: {type(e).__name__}: {e}")
        return None
    print(f"  {TIPUSNEV[tipus]}: {mezok} mező, {figy} figyelmeztetés.")
    print(f"  Pontozólap: {ut}")
    return ut


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="*", type=Path)
    ap.add_argument("--nem-var", action="store_true", help="ne kérdezzen és ne várjon (teszteléshez)")
    ap.add_argument("--szerkezet", action="store_true", help="pontozólap helyett maszkolt szerkezetleírás")
    a = ap.parse_args(argv)

    if a.szerkezet:
        cim, bat, mit, program = ("PDF-szerkezet feltárása (maszkolt)", "Szerkezet_PDF.bat",
                                  "szerkezetleírás", "a Jegyzettömbben")
        muvelet = feldolgoz_szerkezet
    else:
        cim, bat, mit, program = ("PDF-kinyerés mérése (TTNY-lekérdezés, tárolt cégkivonat)", "Meres_PDF.bat",
                                  "pontozólap", "Excelben")
        muvelet = feldolgoz
    print(cim)
    print("=" * 56)
    if not a.pdf:
        print(f"\nHúzzon egy vagy több PDF-et az egérrel a {bat} ikonjára.")
        elkeszult = []
    else:
        elkeszult = [ut for pdf in a.pdf if (ut := muvelet(pdf)) is not None]
    if elkeszult and a.szerkezet:
        print("\nFONTOS: mielőtt a szerkezetleírást továbbadja, nézze át: ha bármely sorban "
              "olvasható név, cím vagy szám maradt, írja át X-re.")

    if elkeszult and not a.nem_var:
        valasz = input(f"\nMegnyissam a(z) {len(elkeszult)} {mit}t {program}? (i/n): ")
        if valasz.strip().lower().startswith("i"):
            for ut in elkeszult:
                os.startfile(ut)
    if a.nem_var:  # tesztelés: a kód jelzi, minden PDF feldolgozható volt-e
        return 0 if len(elkeszult) == len(a.pdf) else 1
    input("\nA bezáráshoz nyomja meg az Enter billentyűt.")
    return 0  # a .bat a nem nulla kódot váratlan hibának veszi


if __name__ == "__main__":
    sys.exit(main())
