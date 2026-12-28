"""Beolvasás utáni ellenőrzések (figyelmeztetések az Adminnak).

* **Fájlkor-jelzés:** a cégkivonat régebbi-e, mint az aktuális átvilágítás kezdete
  (pl. egy korábbi felülvizsgálatból maradt). A 30 napos hatályszabályt nem
  ellenőrizzük, mert a kivonatot minden átvilágításhoz frissen töltik le.
* **Azonosság:** ugyanarról a cégről szól-e a cégkivonat és a TTNY-lekérdezés
  (cégjegyzékszám, adószám-törzsszám). Ez nem a tulajdonosok összevetése, csak a
  rossz párosítás ellen véd.
"""
from __future__ import annotations

import re
from datetime import date

from .kinyeres.modellek import Cegkivonat, TtnyLekerdezes


def fajlkor(ck: Cegkivonat, atvilagitas_kezdete: date) -> str | None:
    """Figyelmeztetés, ha a cégkivonat az átvilágítás kezdete előtt készült."""
    keszult = ck.keszult.idopont() if ck.keszult else None
    if keszult is None:
        return "A cégkivonat elkészítésének időpontja nem ismerhető fel; kérem, ellenőrizze, hogy friss-e."
    if keszult.date() < atvilagitas_kezdete:
        return (f"A cégkivonat elkészítésének dátuma ({keszult:%Y.%m.%d.}) korábbi, mint az átvilágítás "
                f"kezdete ({atvilagitas_kezdete:%Y.%m.%d.}). Kérem, töltsön le friss cégkivonatot.")
    return None


def azonossag(ck: Cegkivonat, ttny: TtnyLekerdezes) -> list[str]:
    """Figyelmeztetések, ha a két dokumentum láthatóan nem ugyanarról a cégről szól."""
    ki = []
    a = ttny.adatszolgaltato
    for nev, c, t, hossz in (("cégjegyzékszám", ck.cegjegyzekszam, a.cegjegyzekszam, None),
                             ("adószám (törzsszám)", ck.adoszam, a.adoszam, 8)):
        if c is None or t is None:
            continue
        cs, ts = _szamjegyek(c.ertek)[:hossz], _szamjegyek(t.ertek)[:hossz]
        if cs and ts and cs != ts:
            ki.append(f"A cégkivonat és a TTNY-lekérdezés {nev}a eltér: „{c.ertek}” – „{t.ertek}”. "
                      "Lehet, hogy két különböző cég dokumentumát olvasta be.")
    return ki


def ugyfel_egyezes(cgj: str | None, adoszam: str | None, nyt_cgj, nyt_adoszam, ugyfel: str) -> list[str]:
    """Figyelmeztetés, ha a beolvasott irat nem a kiválasztott (meglévő) ügyfélé."""
    ki = []
    for nev, irat, nyt, hossz in (("cégjegyzékszáma", cgj, nyt_cgj, None), ("adószáma (törzsszám)", adoszam, nyt_adoszam, 8)):
        i, n = _szamjegyek(irat or "")[:hossz], _szamjegyek(str(nyt or ""))[:hossz]
        if i and n and i != n:
            ki.append(f"A beolvasott irat {nev} („{irat}”) eltér a kiválasztott ügyfélétől ({ugyfel}: „{nyt}”). "
                      "Ellenőrizze, hogy a megfelelő ügyfelet választotta-e.")
    return ki


def _szamjegyek(s: str) -> str:
    return re.sub(r"\D", "", s)
