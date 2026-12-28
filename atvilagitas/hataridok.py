"""Határidők és teendők számítása Pythonban – a munkafüzet képleteivel azonos szabályokkal.

Miért kell: a munkafüzet a teendőket Excel-képletekkel számolja (Ügyfelek lap,
„Teendők” oszlop), de az openpyxl a képleteket nem számolja ki, és a program
mentése után a fájlban nincs kiszámolt érték, amíg az Excel újra nem menti.
A program ezért ugyanezeket a szabályokat itt is alkalmazza.
A tesztek összevetik az eredményt az Excel által számolt értékekkel.

Korlát: az eltérésjelzés határideje – a
munkafüzet WORKDAY(…; 5) képletével egyezően – csak a hétvégéket hagyja ki, a
munkaszüneti napokat és az áthelyezett munkanapokat nem.
"""
from __future__ import annotations

import calendar
import re
import shutil
import tempfile
import warnings
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import openpyxl

from .nyilvantartas.besorolas import sor_adatai

FEJLEC_SOR, ELSO_ADATSOR = 3, 4
FIGYELMEZTETESI_NAPOK = 30

# A teendők szövege (a munkafüzet képletével azonos) és típusa
MEGORZES = "Megőrzési idő lejárt – adatok törlése (Pmt. 57. §)"
ADATLAP = "Aláírt adatlap hiányzik"
TTNY_HIANY = "TTNY-lekérdezés hiányzik"
ELTERES_DATUM = "Eltérés megállapításának dátuma hiányzik"
ELTERESJELZES = "TTNY-eltérés: eltérésjelzés szükséges"
BESOROLAS = "Kockázati besorolás hiányzik"
INDOKLAS = "Besorolás indoka hiányzik"
FELULV_LEJART = "Felülvizsgálat lejárt"
FELULV_30 = "Felülvizsgálat 30 napon belül"
OKMANY_LEJART = "Lejárt okmány"
OKMANY_30 = "Okmány 30 napon belül lejár"
# A teendő a rögzítésre figyelmeztet; a v7 munkafüzet képlete is ezt a szöveget adja.
# A v6 munkafüzet képlete még a régi szöveget adta („… nyilatkozat hiányzik”); a régebbi munkafüzetekkel való
# összevetéshez a régi szöveg is megmarad.
KOZSZEREPLO = "Kiemelt közszereplői nyilatkozat rögzítése"
KOZSZEREPLO_V6 = "Kiemelt közszereplői nyilatkozat hiányzik"
SZANKCIO = "Szankciós találat – vizsgálat szükséges"
SZERZODES = "Határozott idejű szerződés lejár"

# Számlálók (a munkafüzet Teendők lapjának megfelelően)
SZAMLALOK = [("Lejárt felülvizsgálat", FELULV_LEJART), ("Lejárt okmány", OKMANY_LEJART),
             ("TTNY-eltérésjelzés szükséges", ELTERESJELZES), ("Törlendő (megőrzési idő lejárt)", MEGORZES)]


@dataclass
class Teendo:
    szoveg: str
    surgos: bool  # piros: lejárt határidő, hiányzó kötelező adat, eltérés
    hamarosan: bool = False  # lila: 30 napon belül esedékes


@dataclass
class UgyfelAllapot:
    azonosito: str
    nev: str
    tipus: str
    megszunt: bool
    kockazati_szint: str
    kovetkezo_felulvizsgalat: date | None
    legkorabbi_okmanylejarat: date | None
    elteresjelzes_hatarideje: date | None
    megorzes_vege: date | None
    teendok: list[Teendo] = field(default_factory=list)
    # tájékoztató (nem teendő): a legutóbbi besorolás korábbi szabályzatváltozat szerint készült
    besorolas_valtozata: str | None = None
    regi_szabalyzat: bool = False
    legutobbi_besorolas: date | None = None

    @property
    def allapot(self) -> str:
        if self.megszunt:
            return "Teendő" if self.teendok else "Megszűnt"
        return "Teendő" if self.teendok else "Rendben"

    @property
    def teendok_szovege(self) -> str:
        """A munkafüzet „Teendők” oszlopával azonos alak („…; …; ”)."""
        return "".join(t.szoveg + "; " for t in self.teendok)


# ---------------------------------------------------------------------- dátumszámítás
def edate(d: date, honap: int) -> date:
    """Az Excel EDATE függvénye: ugyanaz a nap n hónappal később (hónap végén levágva)."""
    h = d.month - 1 + honap
    ev, ho = d.year + h // 12, h % 12 + 1
    return date(ev, ho, min(d.day, calendar.monthrange(ev, ho)[1]))


def workday(d: date, napok: int) -> date:
    """Az Excel WORKDAY függvénye ünnepnaplista nélkül: csak a hétvégét hagyja ki."""
    while napok > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            napok -= 1
    return d


# ---------------------------------------------------------------------- beolvasás
def _datum(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    return v if isinstance(v, date) else None


def _ures(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def adatlapra_var(kikuldve, visszaerkezett) -> bool:
    """Várjuk-e az aláírt adatlapot: kiküldtük, és még nem érkezett vissza, vagy a visszaérkezés korábbi a
    (legutóbbi) kiküldésnél – meglévő ügyfélnek újra kiküldött szerződés. Azonos nap: visszaérkezett.
    A munkafüzet (v7) képlete ugyanez: IF(AND(T<>"",OR(U="",U<T)),"Aláírt adatlap hiányzik; ","")."""
    if _ures(kikuldve):
        return False
    if _ures(visszaerkezett):
        return True
    k, v = _datum(kikuldve), _datum(visszaerkezett)
    return k is not None and v is not None and v < k


def _lap_sorai(ws) -> list[dict[str, object]]:
    fejlecek = {c.column: re.sub(r"\s+", " ", str(c.value)).strip() for c in ws[FEJLEC_SOR] if c.value}
    sorok = []
    for sor in ws.iter_rows(min_row=ELSO_ADATSOR):
        adat = {fejlecek[c.column]: c.value for c in sor if c.column in fejlecek}
        if any(not _ures(v) and not (isinstance(v, str) and v.startswith("=")) for v in adat.values()):
            sorok.append(adat)
    return sorok


def _mezo(sor: dict, eleje: str):
    """Érték a fejléc eleje alapján (a hosszú fejlécek miatt), képlet esetén None."""
    for k, v in sor.items():
        if k.startswith(eleje):
            return None if isinstance(v, str) and v.startswith("=") else v
    return None


ALAP_LAPOK = ("Ügyfelek", "Személyek", "Kockázati besorolások")


def beolvas(ut: str | Path, lapok: tuple[str, ...] = ALAP_LAPOK) -> dict[str, list[dict[str, object]]]:
    """A számításhoz szükséges lapok sorai. Ideiglenes másolatból olvas, így akkor is működik,
    ha a munkafüzet nyitva van az Excelben."""
    with tempfile.TemporaryDirectory() as d:
        masolat = Path(d) / "nyilvantartas.xlsx"
        shutil.copy2(ut, masolat)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            wb = openpyxl.load_workbook(masolat)
        try:
            return {lap: _lap_sorai(wb[lap]) for lap in lapok if lap in wb.sheetnames}
        finally:
            wb.close()


# ---------------------------------------------------------------------- számítás
def _besorolasok(sorok: list[dict]) -> dict[str, list[dict]]:
    """Ügyfelenként a besorolások lapsorrendben, a „Hiányzó indoklás” kiszámításával."""
    ki: dict[str, list[dict]] = {}
    for s in sorok:
        a = _mezo(s, "Ügyfél-azonosító")
        if _ures(a):
            continue
        elozok = ki.setdefault(a, [])
        szint = _mezo(s, "Megállapított kockázati szint") or ""
        indok = _mezo(s, "Indoklás")
        sorszam = len(elozok) + 1
        korabbi = elozok[-1]["szint"] if elozok else ""
        valtozott = sorszam > 1 and szint != "" and korabbi != szint
        hianyzo = _ures(indok) and ((sorszam == 1 and szint in ("alacsony", "magas")) or valtozott)
        valtozat, tenyezok = sor_adatai(s)
        elozok.append({"szint": szint, "datum": _datum(_mezo(s, "Besorolás / felülvizsgálat dátuma")),
                       "hianyzo_indoklas": hianyzo, "valtozat": valtozat, "tenyezok": tenyezok,
                       "indoklas": indok, "besorolta": _mezo(s, "Besorolta")})
    return ki


def regi_szabalyzat(valtozat: str | None, datum: date | None, aktualis: str, hatalybalepes: date | None) -> bool:
    """Korábbi szabályzatváltozat szerint készült-e a besorolás. Ha a változat nincs rögzítve (régi sor,
    v5 munkafüzet), a besorolás dátumát vetjük össze az aktuális változat hatálybalépésével."""
    if valtozat:
        return valtozat != aktualis
    return bool(datum and hatalybalepes and datum < hatalybalepes)


def szamol(adatok: dict[str, list[dict]], ma: date, szabalyzat: tuple[str, date | None] | None = None,
           felulvizsgalat_honap: int = 12) -> list[UgyfelAllapot]:
    """``szabalyzat``: az aktuális (változat, hatálybalépés) a tényezőtáblázatból – a tájékoztató jelzéshez."""
    besorolasok = _besorolasok(adatok["Kockázati besorolások"])
    szemelyek: dict[str, list[dict]] = {}
    for s in adatok["Személyek"]:
        if not _ures(b := _mezo(s, "Ügyfél-azonosító")):
            szemelyek.setdefault(b, []).append(s)

    ki = []
    for u in adatok["Ügyfelek"]:
        a = _mezo(u, "Ügyfél-azonosító")
        if _ures(a):
            continue
        besor = besorolasok.get(a, [])
        datumok = [b["datum"] for b in besor if b["datum"]]
        kovetkezo = edate(max(datumok), felulvizsgalat_honap) if datumok else None
        szint = besor[-1]["szint"] if besor else ""
        sz = szemelyek.get(a, [])
        kozszereplo = [_mezo(s, "Kiemelt közszereplő") for s in sz]
        okmany = [d for s in sz if (d := _datum(_mezo(s, "Okmány érvényessége")))]
        legkorabbi = min(okmany) if okmany else None
        megszunes = _datum(_mezo(u, "Üzleti kapcsolat megszűnése"))
        megorzes = edate(megszunes, 96) if megszunes else None
        elteres = _mezo(u, "Eltérés a TTNY-től")
        elteres_datum = _datum(_mezo(u, "Eltérés megállapítva"))
        hatarido = workday(elteres_datum, 5) if elteres == "eltérés" and elteres_datum else None

        t: list[Teendo] = []
        if megszunes:
            if megorzes < ma:
                t.append(Teendo(MEGORZES, True))
        else:
            if adatlapra_var(_mezo(u, "Adatlap kiküldve"), _mezo(u, "Aláírt adatlap visszaérkezett")):
                t.append(Teendo(ADATLAP, True))
            if _mezo(u, "Ügyfél típusa") != "magánszemély" and _ures(_mezo(u, "TTNY-lekérdezés ideje")):
                t.append(Teendo(TTNY_HIANY, True))
            if elteres == "eltérés" and elteres_datum is None:
                t.append(Teendo(ELTERES_DATUM, True))
            if elteres == "eltérés" and _ures(_mezo(u, "Eltérésjelzés beküldve")):
                t.append(Teendo(ELTERESJELZES, True))
            if szint == "":
                t.append(Teendo(BESOROLAS, True))
            if any(b["hianyzo_indoklas"] for b in besor):
                t.append(Teendo(INDOKLAS, True))
            if kovetkezo:
                if kovetkezo < ma:
                    t.append(Teendo(FELULV_LEJART, True))
                elif (kovetkezo - ma).days <= FIGYELMEZTETESI_NAPOK:
                    t.append(Teendo(FELULV_30, False, True))
            if legkorabbi:
                if legkorabbi < ma:
                    t.append(Teendo(OKMANY_LEJART, True))
                elif (legkorabbi - ma).days <= FIGYELMEZTETESI_NAPOK:
                    t.append(Teendo(OKMANY_30, False, True))
            if "igen" not in kozszereplo and any(_ures(k) for k in kozszereplo):
                t.append(Teendo(KOZSZEREPLO, True))
            if _mezo(u, "Szankciós találat") == "igen":
                t.append(Teendo(SZANKCIO, True))
            vege = _datum(_mezo(u, "Határozott idő vége"))
            if _mezo(u, "Szerződés időtartama") == "határozott" and vege and (vege - ma).days <= FIGYELMEZTETESI_NAPOK:
                t.append(Teendo(SZERZODES, vege < ma, vege >= ma))

        allapot = UgyfelAllapot(a, _mezo(u, "Név / cégnév") or "", _mezo(u, "Ügyfél típusa") or "",
                                megszunes is not None, szint, kovetkezo, legkorabbi, hatarido, megorzes, t)
        if besor:
            utolso = max(besor, key=lambda b: b["datum"] or date.min)
            allapot.besorolas_valtozata = utolso["valtozat"]
            allapot.legutobbi_besorolas = utolso["datum"]
            if szabalyzat and not megszunes:
                allapot.regi_szabalyzat = regi_szabalyzat(utolso["valtozat"], utolso["datum"], *szabalyzat)
        ki.append(allapot)
    return ki


besorolasok = _besorolasok  # ügyfelenként a besorolási sorok (a Kockázati besorolás képernyőnek)


def szamlalok(allapotok: list[UgyfelAllapot]) -> dict[str, int]:
    """A Teendők lap számlálói."""
    ki = {"Aktív ügyfelek": sum(not a.megszunt for a in allapotok),
          "Teendővel érintett ügyfelek": sum(a.allapot == "Teendő" for a in allapotok)}
    for nev, szoveg in SZAMLALOK:
        ki[nev] = sum(any(t.szoveg == szoveg for t in a.teendok) for a in allapotok)
    return ki
