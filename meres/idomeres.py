"""A program gépi futási ideje a ③, ④ és ⑪ lépésnél, a szintetikus mintaügyfeleken.

Csak a program saját számítási idejét méri, az emberi ellenőrzést (③/b, a szerződés átnézése)
nem. A ③ lépés: a két PDF beolvasása, a kinyerés, az ellenőrző nézet adatsorai és a PDF-ek
első oldalának képe. A ④ lépés: a keretszerződés és az adatlap kitöltése a minta-sablonnal.
A ⑪ lépés: a jóváhagyott adatok beírása a nyilvántartás (v7) egy ideiglenes másolatába.

Futtatás a program mappájából::

    .venv\\Scripts\\python.exe -m meres.idomeres [ismétlésszám]
"""
from __future__ import annotations

import platform
import shutil
import statistics
import sys
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import forraskep as fk
from atvilagitas import sablonkitoltes as sk
from atvilagitas.nyilvantartas.atvetel import atvesz
from meres.elvart import cegkivonat_pdf, ttny_pdf

GYOKER = Path(__file__).resolve().parent.parent
NYILVANTARTAS = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
SABLON = GYOKER / "sablonok" / "minta_keretszerzodes_adatlap.docx"
UGYFELEK = ("Ü-0001", "Ü-0002", "Ü-0003", "Ü-0004")
TANACSADO = {"szekhely": "1000 Budapest, Minta tér 1.", "cegjegyzekszam": "01-09-000000",
             "adoszam": "10000000-2-41", "email": "info@minta.example", "telefon": "+36 1 000 0000"}
NAP = date(2026, 12, 15)


def _lepes3(fajlok):
    ck, ttny, dok, hibak = ea.dokumentumok_beolvasasa(fajlok)
    assert not hibak, hibak
    ea.adatsorok(ck, ttny)
    for d in dok.values():
        fk.oldalkep(d.adat, 1)
    return ck, ttny


def _lepes4(ck, ttny, sablon: bytes):
    docx, _, _ = sk.kitolt(sablon, sk.adatok_osszeallitasa(ck, ttny, TANACSADO))
    return docx


def _lepes11(ut: Path, ugyfel: str, ck, ttny):
    atvesz(ut, ck, ttny, "Mérés", ugyfel=ugyfel, ma=NAP, kezdete=NAP, jovahagyas=datetime(2026, 12, 15, 10, 0))


def meres(ismetles: int = 5) -> dict[str, list[float]]:
    idok: dict[str, list[float]] = {"③": [], "④": [], "⑪": []}
    sablon = SABLON.read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        for kor in range(ismetles + 1):  # az első kör bemelegítés (modulbetöltés, gyorsítótár), nem számít
            for ugyfel in UGYFELEK:
                fajlok = [(p.name, p.read_bytes()) for p in (cegkivonat_pdf(ugyfel), ttny_pdf(ugyfel))]
                ut = Path(tmp) / f"ny_{kor}_{ugyfel}.xlsx"
                shutil.copy2(NYILVANTARTAS, ut)  # a másolás ideje nem számít

                t0 = time.perf_counter()
                ck, ttny = _lepes3(fajlok)
                t1 = time.perf_counter()
                _lepes4(ck, ttny, sablon)
                t2 = time.perf_counter()
                _lepes11(ut, ugyfel, ck, ttny)
                t3 = time.perf_counter()
                if kor:
                    idok["③"].append(t1 - t0)
                    idok["④"].append(t2 - t1)
                    idok["⑪"].append(t3 - t2)
    return idok


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows-konzol kódlapja nem ismeri a ③ jelet
    ismetles = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    idok = meres(ismetles)
    print(f"Gép: {platform.processor() or platform.machine()}; {platform.system()} {platform.release()}; "
          f"Python {platform.python_version()}")
    print(f"Mintaügyfelek: {len(UGYFELEK)}; ismétlés: {ismetles}; mérés/lépés: {len(idok['③'])}")
    print("Lépés | medián (s) | min (s) | max (s)")
    for lepes, ertekek in idok.items():
        print(f"{lepes} | {statistics.median(ertekek):.2f} | {min(ertekek):.2f} | {max(ertekek):.2f}")


if __name__ == "__main__":
    main()
