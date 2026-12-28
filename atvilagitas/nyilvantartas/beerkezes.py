"""A beérkezett iratokkal kapcsolatos beírások a nyilvántartásba (⑧/b, ⑨).

Minden művelet egy mentés: biztonsági másolat, Változásnapló, a legördülők visszaállítása.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from ..iratok import NEM_SZUKSEGES
from .excel import Nyilvantartas, NyilvantartasHiba
from .. import naptar

FORRAS = "beérkezett iratok"
ELTERES_ERTEKEK = ["egyezik", "eltérés", "nincs adat", "nem releváns"]


def _szemely_sora(ny: Nyilvantartas, ugyfel: str, szemely_azon: str) -> tuple[int, dict]:
    for sor, adat in ny.szemelyek(ugyfel):
        if adat.get("Személy-azonosító") == szemely_azon:
            return sor, adat
    raise NyilvantartasHiba(f"A(z) {szemely_azon} személy nem található az ügyfélnél ({ugyfel}).")


def _d(x: date | None):
    return datetime(x.year, x.month, x.day) if x else None


def okmany(ut: Path, felhasznalo: str, ugyfel: str, szemely_azon: str, tipus: str, ervenyesseg: date,
           azonositas: date | None = None) -> Path | None:
    """Az okmány típusa és érvényessége (és az azonosítás dátuma) a Személyek lapra."""
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        sor, _ = _szemely_sora(ny, ugyfel, szemely_azon)
        ny.szemely_beallit(sor, ugyfel, {"Okmány típusa": tipus, "Okmány érvényessége": _d(ervenyesseg),
                                         "Azonosítás dátuma": _d(azonositas or naptar.ma())}, FORRAS)
        return ny.mentes()


def nem_szukseges_beallit(ut: Path, felhasznalo: str, ugyfel: str, szemely_azon: str, ertek: bool) -> Path | None:
    """A „nem szükséges” jelölés felvétele vagy törlése a személy Megjegyzés mezőjében."""
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        sor, adat = _szemely_sora(ny, ugyfel, szemely_azon)
        reszek = [r.strip() for r in str(adat.get("Megjegyzés") or "").split(";") if r.strip()]
        reszek = [r for r in reszek if r.casefold() != NEM_SZUKSEGES.casefold()]
        if ertek:
            reszek.append(NEM_SZUKSEGES)
        ny.szemely_beallit(sor, ugyfel, {"Megjegyzés": "; ".join(reszek) or None}, FORRAS)
        return ny.mentes()


KOZSZEREPLO = "Kiemelt közszereplő (nyilatkozat alapján)"
KOZSZEREPLO_ERTEKEK = ["igen", "nem"]


def kozszereplo_beallit(ut: Path, felhasznalo: str, ugyfel: str, ertekek: dict[str, str]) -> Path | None:
    """Az adatlap kiemelt közszereplői nyilatkozata személyenként (igen / nem) a Személyek lapra."""
    if any(v not in KOZSZEREPLO_ERTEKEK for v in ertekek.values()):
        raise ValueError(f"Érvénytelen érték; lehetséges: {', '.join(KOZSZEREPLO_ERTEKEK)}")
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        for szemely_azon, ertek in ertekek.items():
            sor, _ = _szemely_sora(ny, ugyfel, szemely_azon)
            ny.szemely_beallit(sor, ugyfel, {KOZSZEREPLO: ertek}, FORRAS)
        return ny.mentes()


def uj_szemely(ut: Path, felhasznalo: str, ugyfel: str, nev: str, szerep: str, jelleg: str | None = None,
               merteke: float | None = None) -> tuple[str, Path | None]:
    """Új személy a Személyek lap végére, „adatlap” adatforrással."""
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        if ny.ugyfel_sora(ugyfel) is None:
            raise NyilvantartasHiba(f"Az ügyfél nem található: {ugyfel}")
        adatok = {"Név": nev.strip(), "Szerep": szerep.strip(), "Adatforrás": "adatlap",
                  "Érdekeltség jellege (Pmt. 3. § 38.)": jelleg or None, "Érdekeltség mértéke (%)": merteke}
        azon = ny.szemely_hozzaad(ugyfel, {k: v for k, v in adatok.items() if v not in (None, "")}, FORRAS)
        return azon, ny.mentes()


def dontes(ut: Path, felhasznalo: str, ugyfel: str, *, hianytalan: bool, visszaerkezett: date | None,
           adatlap_helye: str | None, elteres: str | None, adatlap_szerinti_tt: str | None = None,
           ma: date | None = None) -> Path | None:
    """Az Admin két döntése (⑧/b): „Hiánytalan?” és „Eltérés a TTNY-től?”.

    Hiánytalan: az aláírt adatlap visszaérkezésének dátuma és helye. Eltérés: a jelölés, eltérésnél az
    adatlap szerinti tényleges tulajdonos(ok) és a megállapítás dátuma (ebből számol a munkafüzet
    5 munkanapos eltérésjelzési határidőt).
    """
    ma = ma or naptar.ma()
    if elteres is not None and elteres not in ELTERES_ERTEKEK:
        raise ValueError(f"Érvénytelen eltérésjelölés: {elteres}")
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        if ny.ugyfel_sora(ugyfel) is None:
            raise NyilvantartasHiba(f"Az ügyfél nem található: {ugyfel}")
        adatok: dict[str, object] = {}
        if hianytalan:
            adatok["Aláírt adatlap visszaérkezett"] = _d(visszaerkezett or ma)
            adatok["Adatlap helye (fájl)"] = adatlap_helye
        if elteres:
            adatok["Eltérés a TTNY-től (Admin jelöli)"] = elteres
            if elteres == "eltérés":
                adatok["Tényleges tulajdonos(ok) az adatlap szerint (ha eltér)"] = adatlap_szerinti_tt or None
                if not ny.ugyfel_ertek(ugyfel, "Eltérés megállapítva (dátum)"):
                    adatok["Eltérés megállapítva (dátum)"] = _d(ma)
        ny.ugyfel_beallit(ugyfel, adatok, FORRAS)
        return ny.mentes()


def emlekezteto_rogzitese(ut: Path, felhasznalo: str, ugyfel: str, hianyok: list[str],
                          datum: date | None = None) -> Path | None:
    """⑨ Az emlékeztető kiküldésének rögzítése a Megjegyzés oszlopban (és így a Változásnaplóban)."""
    datum = datum or naptar.ma()
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        regi = str(ny.ugyfel_ertek(ugyfel, "Megjegyzés") or "")
        uj = f"{datum:%Y.%m.%d.}: hiánypótlási emlékeztető kiküldve ({', '.join(hianyok)})"
        ny.ugyfel_beallit(ugyfel, {"Megjegyzés": f"{regi}; {uj}" if regi else uj}, FORRAS)
        return ny.mentes()
