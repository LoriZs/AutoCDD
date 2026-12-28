"""Az iratok mentése az ügyfélmappába egységes fájlnévvel (a folyamat ⑩ lépése).

Hely: az iratok (cégkivonat, TTNY, később az okmánymásolatok, cégstruktúra) a
``<ügyfélmappák>/<Ügyfélnév>/Szerződés/Átvilágítás/``, a kitöltött keretszerződés és adatlap
a ``<ügyfélmappák>/<Ügyfélnév>/Szerződés/`` mappába kerül.
Fájlnév: ``ÉÉÉÉHHNN_Ügyfélnév_Ü-0001_irattípus.pdf``.

Tervezési döntések:
* ha az ügyfélnek már van mappája, azt használjuk (a név kis- és nagybetűtől, ékezettől
  függetlenül egyezik, vagy a mappában már van az ügyfél azonosítóját viselő irat);
  újnál a rövidített nevet;
* a fájlnév dátuma az irat saját dátuma (a cégkivonat elkészítése, a TTNY-lekérdezés napja).

Meglévő fájlt a program nem ír felül: azonos tartalomnál a meglévőt használja,
eltérőnél sorszámot ad a névhez.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from pathlib import Path

SZERZODES_MAPPA = Path("Szerződés")
ALMAPPA = SZERZODES_MAPPA / "Átvilágítás"
TILTOTT = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def biztonsagos_nev(s: str) -> str:
    """Windows-fájlnévben használható alak (tiltott karakterek nélkül, ékezetek megmaradnak)."""
    s = re.sub(r"\s+", " ", TILTOTT.sub(" ", s)).strip()
    return s.rstrip(". ") or "Ügyfél"


def ugyfel_mappaja(gyoker: Path, azonosito: str, rovid_nev: str | None, nev: str | None) -> Path:
    """A meglévő ügyfélmappa, vagy az újonnan létrehozandó mappa útja (még nem hozza létre).

    Meglévőnek számít az a mappa, amelynek neve a rövidített vagy a teljes névvel egyezik,
    illetve amelyben már van az ügyfél azonosítóját viselő irat.
    """
    nevek = {_osszevetheto(biztonsagos_nev(n)) for n in (rovid_nev, nev) if n}
    if gyoker.is_dir():
        mappak = [m for m in gyoker.iterdir() if m.is_dir()]
        for m in mappak:
            if _osszevetheto(m.name) in nevek:
                return m
        for m in mappak:
            if (m / ALMAPPA).is_dir() and any(f"_{azonosito}_" in f.name for f in (m / ALMAPPA).iterdir()):
                return m
    return gyoker / biztonsagos_nev(rovid_nev or nev or azonosito)


def _osszevetheto(s: str) -> str:
    """Kis- és nagybetűtől, ékezettől független alak (a kézzel létrehozott mappák miatt)."""
    s = unicodedata.normalize("NFKD", s.casefold())
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip(" .")


def fajlnev(datum: date, ugyfelnev: str, azonosito: str, irattipus: str, kiterjesztes: str = ".pdf") -> str:
    return f"{datum:%Y%m%d}_{biztonsagos_nev(ugyfelnev)}_{azonosito}_{biztonsagos_nev(irattipus)}{kiterjesztes}"


def ment(mappa: Path, nev: str, tartalom: bytes) -> tuple[Path, bool]:
    """Mentés felülírás nélkül. Visszaadja az utat, és hogy új fájl keletkezett-e."""
    mappa.mkdir(parents=True, exist_ok=True)
    ut = mappa / nev
    n = 2
    while ut.exists():
        if ut.read_bytes() == tartalom:
            return ut, False
        ut = mappa / f"{Path(nev).stem}_{n}{Path(nev).suffix}"
        n += 1
    ut.write_bytes(tartalom)
    return ut, True


def iratok(mappa: Path) -> list[Path]:
    """Az ügyfél Szerződés mappájának összes fájlja (almappákkal), a zárolófájlok nélkül."""
    gyoker = mappa / SZERZODES_MAPPA
    if not gyoker.is_dir():
        return []
    return sorted((f for f in gyoker.rglob("*") if f.is_file() and not f.name.startswith("~$")),
                  key=lambda f: (f.parent != gyoker, str(f.parent), f.name))


def legfrissebb_pdfek(mappa: Path) -> dict[str, Path]:
    """Az Átvilágítás mappa legfrissebb cégkivonata és TTNY-lekérdezése (típus → fájl).

    A típust a tartalom alapján ismeri fel; a frissességet a fájlnév elején álló dátum
    (ÉÉÉÉHHNN), ennek hiányában a módosítás ideje dönti el.
    """
    from .forraskep import tipus_felismerese

    ki: dict[str, tuple[tuple, Path]] = {}
    hely = mappa / ALMAPPA
    for f in (hely.glob("*.pdf") if hely.is_dir() else []):
        tipus = tipus_felismerese(f.read_bytes())
        if tipus is None:
            continue
        m = re.match(r"^(\d{8})_", f.name)
        kulcs = (m[1] if m else "", f.stat().st_mtime)
        if tipus not in ki or kulcs > ki[tipus][0]:
            ki[tipus] = (kulcs, f)
    return {t: f for t, (_, f) in ki.items()}
