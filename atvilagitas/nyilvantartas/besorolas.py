"""A kockázati besorolás (⑥) rögzítése a nyilvántartás „Kockázati besorolások” lapján.

Új sor kerül a lap első üres sorába (az azonosító oszlop szerint). A képletoszlopok (ügyfélnév,
sorszám, korábbi szint, „Változott?”, „Hiányzó indoklás”) a generálószkript szerint előre ki
vannak töltve; ha a sor már az előkészített tartományon kívül esik, a program ugyanazokat a
képleteket írja be. Az Ügyfelek lap AH–AL oszlopa ebből számolja az aktuális szintet és a
következő felülvizsgálatot.

A „Szabályzat-változat” és a „Fennálló kockázati tényezők (azonosítók)” oszlop a v6 munkafüzetben
jelenik meg. Az oszlopokat a program a fejlécszöveg alapján keresi; ha nincsenek meg (v5),
a két adat a Megjegyzés oszlopba kerül, hogy ne vesszen el.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from .excel import ELSO_ADATSOR, Nyilvantartas, NyilvantartasHiba

FORRAS = "kockázati besorolás"
LAP = "Kockázati besorolások"
VALTOZAT = "Szabályzat-változat"
TENYEZOK = "Fennálló kockázati tényezők (azonosítók)"
# a hosszú fejléceket a program az elejük alapján keresi (a v6-ban a zárójeles rész változhat)
DATUM = "Besorolás / felülvizsgálat dátuma"
SZINT = "Megállapított kockázati szint"
INDOKLAS = "Indoklás"
BESOROLTA = "Besorolta / felülvizsgálta"
MEGJEGYZES = "Megjegyzés"
# a Megjegyzés oszlopba kerülő alak, ha a két új oszlop hiányzik (a beolvasás ezt is felismeri)
MEGJ_VALTOZAT, MEGJ_TENYEZOK = "Szabályzat-változat:", "Fennálló kockázati tényezők:"


def _fejlec(ny: Nyilvantartas, eleje: str) -> str:
    """A lap fejléce, amely a megadott szöveggel kezdődik."""
    for c in ny.wb[LAP][3]:
        if c.value and str(c.value).strip().startswith(eleje):
            return str(c.value)
    raise NyilvantartasHiba(f"A(z) „{LAP}” lapon nincs „{eleje}…” fejlécű oszlop.")


def _kepletek(r: int) -> dict[str, str]:
    """A lap képletoszlopai egy sorra (a munkafüzet előkészített soraival egyezően)."""
    return {
        "B": f'=IF(A{r}="","",IFERROR(INDEX(Ügyfelek!$C:$C,MATCH(A{r},Ügyfelek!$A:$A,0)),"ismeretlen ügyfél"))',
        "C": f'=IF(A{r}="","",COUNTIF($A${ELSO_ADATSOR}:A{r},A{r}))',
        "E": f'=IF(OR(A{r}="",C{r}=1),"",IFERROR(LOOKUP(2,1/($A${ELSO_ADATSOR}:$A${r - 1}=A{r}),'
             f'$F${ELSO_ADATSOR}:$F${r - 1})&"",""))',
        "G": f'=IF(OR(C{r}="",C{r}=1,F{r}=""),"",IF(E{r}=F{r},"nem","igen"))',
        "J": f'=IF(AND(A{r}<>"",H{r}="",OR(AND(C{r}=1,OR(F{r}="alacsony",F{r}="magas")),G{r}="igen")),"igen","")',
    }


def rogzit(ut: Path, felhasznalo: str, ugyfel: str, *, datum: date, szint: str, indoklas: str, besorolta: str,
           valtozat: str, tenyezok: list[str], megjegyzes: str | None = None) -> Path | None:
    """Új besorolási sor; visszaadja a biztonsági mentés útját."""
    if not besorolta.strip():
        raise NyilvantartasHiba("Adja meg, ki végezte a besorolást (kijelölt vezető).")
    with Nyilvantartas.megnyit(ut, felhasznalo) as ny:
        if ny.ugyfel_sora(ugyfel) is None:
            raise NyilvantartasHiba(f"Az ügyfél nem található: {ugyfel}")
        ws = ny.wb[LAP]
        r = ny._elso_ures_sor(LAP, "Ügyfél-azonosító")
        if ws.cell(r, 2).value in (None, ""):  # az előkészített tartományon kívül
            for betu, keplet in _kepletek(r).items():
                ws[f"{betu}{r}"] = keplet
            ws.cell(r, ny.oszlop(LAP, _fejlec(ny, DATUM))).number_format = "yyyy.mm.dd"
        azonositok = "; ".join(tenyezok)
        megj = [megjegyzes.strip()] if megjegyzes and megjegyzes.strip() else []
        adatok: dict[str, object] = {
            "Ügyfél-azonosító": ugyfel, _fejlec(ny, DATUM): datetime(datum.year, datum.month, datum.day),
            _fejlec(ny, SZINT): szint, _fejlec(ny, INDOKLAS): indoklas.strip() or None,
            _fejlec(ny, BESOROLTA): besorolta.strip()}
        if ny.van_oszlop(LAP, VALTOZAT):
            adatok[VALTOZAT] = valtozat
        else:
            megj.append(f"{MEGJ_VALTOZAT} {valtozat}")
        if ny.van_oszlop(LAP, TENYEZOK):
            adatok[TENYEZOK] = azonositok or None
        else:
            megj.append(f"{MEGJ_TENYEZOK} {azonositok or 'nincs'}")
        adatok[MEGJEGYZES] = "; ".join(megj) or None
        for fejlec, ertek in adatok.items():
            ny._beir(LAP, r, fejlec, ertek, ugyfel, FORRAS)
        return ny.mentes()


def sor_adatai(sor: dict) -> tuple[str | None, str]:
    """Egy beolvasott besorolási sor szabályzat-változata és tényező-azonosítói (a v5 Megjegyzés-alakot is)."""
    valtozat = sor.get(VALTOZAT)
    tenyezok = sor.get(TENYEZOK)
    megj = str(sor.get(MEGJEGYZES) or "")
    if valtozat in (None, "") and MEGJ_VALTOZAT in megj:
        valtozat = megj.split(MEGJ_VALTOZAT, 1)[1].split(";", 1)[0].strip()
    if tenyezok in (None, "") and MEGJ_TENYEZOK in megj:
        tenyezok = megj.split(MEGJ_TENYEZOK, 1)[1]
    return (str(valtozat).strip() if valtozat not in (None, "") else None), str(tenyezok or "")
