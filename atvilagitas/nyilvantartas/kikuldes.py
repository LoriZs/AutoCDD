"""A kiküldött levelek rögzítése a nyilvántartásban (⑦).

A program a levelet nem küldi el, ezért a kiküldést a felhasználó rögzíti („Elküldtem”):

* a keretszerződés és adatlap megküldésekor az Ügyfelek lap „Adatlap kiküldve” mezője kap dátumot
  (ettől jelenik meg a Teendők „Aláírt adatlap hiányzik” sora és a Beérkezett iratok várakozó listája);
* az okmánybekérés (és a szerződéssel együtt kért okmányok) ténye a Megjegyzés oszlopba kerül.

Minden módosítás bekerül a Változásnaplóba.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from .excel import Nyilvantartas, NyilvantartasHiba
from .. import naptar

FORRAS = "kommunikáció"


def _megjegyzes(ny: Nyilvantartas, ugyfel: str, uj: str) -> dict:
    regi = str(ny.ugyfel_ertek(ugyfel, "Megjegyzés") or "")
    return {"Megjegyzés": f"{regi}; {uj}" if regi else uj}


def szerzodes_kikuldve(ut: Path, felhasznalo: str, ugyfel: str, datum: date | None = None,
                       okmanyok: list[str] | None = None) -> Path | None:
    """A keretszerződés és az adatlap kiküldésének napja; ha okmánymásolatot is kértünk, a Megjegyzésbe is."""
    datum = datum or naptar.ma()
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        if ny.ugyfel_sora(ugyfel) is None:
            raise NyilvantartasHiba(f"Az ügyfél nem található: {ugyfel}")
        adatok: dict[str, object] = {"Adatlap kiküldve": datetime(datum.year, datum.month, datum.day)}
        if okmanyok:
            adatok.update(_megjegyzes(ny, ugyfel, f"{datum:%Y.%m.%d.}: okmánymásolat bekérve a szerződéssel "
                                                  f"({', '.join(okmanyok)})"))
        ny.ugyfel_beallit(ugyfel, adatok, FORRAS)
        return ny.mentes()


def okmanybekeres_kikuldve(ut: Path, felhasznalo: str, ugyfel: str, okmanyok: list[str],
                           datum: date | None = None) -> Path | None:
    """Az okmánybekérés kiküldése a Megjegyzés oszlopba (és így a Változásnaplóba)."""
    datum = datum or naptar.ma()
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        if ny.ugyfel_sora(ugyfel) is None:
            raise NyilvantartasHiba(f"Az ügyfél nem található: {ugyfel}")
        ny.ugyfel_beallit(ugyfel, _megjegyzes(ny, ugyfel, f"{datum:%Y.%m.%d.}: okmánybekérés kiküldve "
                                                          f"({', '.join(okmanyok)})"), FORRAS)
        return ny.mentes()
