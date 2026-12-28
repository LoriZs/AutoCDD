"""A beérkezett iratok (⑧/b) és a hiánypótlási emlékeztető (⑨).

A program a tartalmat nem olvassa (nincs OCR): az iratot az
Admin sorolja be (típus, személy), a program egységes néven menti, és a fájlnevek alapján
állítja össze az ellenőrzőlistát. Az aláírást, az olvashatóságot és az adatok egyezését az
Admin ellenőrzi.

Elnevezés (``ÉÉÉÉHHNN_Ügyfélnév_Ü-0001_…``):

* aláírt szerződés és adatlap → ``Szerződés/…_aláírt_keretszerződés_adatlap.pdf``;
* okmánymásolat → ``Szerződés/Átvilágítás/…_okmány_<Személy neve>.pdf``;
* egyéb (pl. cégstruktúra) → ``Szerződés/Átvilágítás/…_egyéb_<leírás>.pdf``.

Az ellenőrzőlistán minden személy okmánya szerepel; aki
nem kell, azt a Személyek lap Megjegyzés mezőjében a ``NEM_SZUKSEGES`` jelölés veszi ki.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from . import ugyfelmappa as um
from . import naptar
from .hataridok import adatlapra_var

ALAIRT = "aláírt szerződés és adatlap"
OKMANY = "okmánymásolat"
EGYEB = "egyéb irat"
IRATTIPUSOK = [ALAIRT, OKMANY, EGYEB]
ALAIRT_JEL = "aláírt_keretszerződés_adatlap"
NEM_SZUKSEGES = "Okmánymásolat nem szükséges"
# A nyilvántartás Értékkészletek lapjának „Okmány típusa” listája (v5)
OKMANYTIPUSOK = ["személyazonosító igazolvány", "útlevél", "vezetői engedély (kártya)", "külföldi okmány"]
FIGYELMEZTETESI_NAPOK = 30
# a bekért okmánymásolat megnevezése
OKMANYMASOLAT = "személyazonosító igazolványának vagy útlevelének, valamint lakcímkártyája első oldalának másolata"

MEGVAN, HIANYZIK, NEM_KELL, LEJART, HAMAROSAN = "megvan", "hiányzik", "nem szükséges", "lejárt", "hamarosan lejár"
NYILVANTARTAS_SZERINT = "a nyilvántartás szerint megérkezett, a fájl nem található"
ROGZITENDO = "adatai rögzítendők"  # a másolat megvan, de az okmány típusa vagy érvényessége nincs a nyilvántartásban
# egyszerű, egyszínű jelek (a képernyő színezi őket)
JEL = {MEGVAN: "✓", HIANYZIK: "✕", NEM_KELL: "–", LEJART: "!", HAMAROSAN: "!", ROGZITENDO: "✎",
       NYILVANTARTAS_SZERINT: "✎"}


# ---------------------------------------------------------------------- elnevezés, mentés
def cel(mappa: Path, azonosito: str, ugyfelnev: str, tipus: str, kiterjesztes: str, datum: date,
        szemely: str | None = None, leiras: str | None = None) -> tuple[Path, str]:
    """Az irat helye és egységes neve."""
    if tipus == ALAIRT:
        return mappa / um.SZERZODES_MAPPA, um.fajlnev(datum, ugyfelnev, azonosito, ALAIRT_JEL, kiterjesztes)
    if tipus == OKMANY:
        if not szemely:
            raise ValueError("Az okmánymásolathoz a személyt is meg kell adni.")
        return mappa / um.ALMAPPA, um.fajlnev(datum, ugyfelnev, azonosito, f"okmány_{szemely}", kiterjesztes)
    if tipus == EGYEB:
        return mappa / um.ALMAPPA, um.fajlnev(datum, ugyfelnev, azonosito, f"egyéb_{leiras or 'irat'}", kiterjesztes)
    raise ValueError(f"Ismeretlen irattípus: {tipus}")


def ment(mappa: Path, azonosito: str, tipus: str, nev: str, tartalom: bytes, datum: date | None = None,
         szemely: str | None = None, leiras: str | None = None) -> tuple[Path, bool]:
    """Egy feltöltött irat mentése egységes néven, felülírás nélkül."""
    hely, fajl = cel(mappa, azonosito, mappa.name, tipus, Path(nev).suffix.lower() or ".pdf",
                     datum or naptar.ma(), szemely, leiras)
    return um.ment(hely, fajl, tartalom)


def besorol(mappa: Path, azonosito: str, fajl: Path, tipus: str, szemely: str | None = None,
            leiras: str | None = None) -> Path:
    """A mappában lévő, nem egységes nevű fájl átnevezése (áthelyezése) egységes névre."""
    datum = date.fromtimestamp(fajl.stat().st_mtime)
    hely, nev = cel(mappa, azonosito, mappa.name, tipus, fajl.suffix.lower(), datum, szemely, leiras)
    ut, _ = um.ment(hely, nev, fajl.read_bytes())
    if ut.resolve() != fajl.resolve():
        fajl.unlink()
    return ut


def besorolatlan(mappa: Path, azonosito: str) -> list[Path]:
    """Az ügyfél Szerződés mappájának azon fájljai, amelyek nem a program elnevezését követik."""
    minta = re.compile(rf"^\d{{8}}_.+_{re.escape(azonosito)}_")
    return [f for f in um.iratok(mappa) if not minta.match(f.name)]


# ---------------------------------------------------------------------- ellenőrzőlista
@dataclass
class Tetel:
    megnevezes: str
    allapot: str
    fajlok: list[Path]
    megjegyzes: str = ""
    szemely_azon: str | None = None
    szemely_nev: str = ""

    @property
    def jel(self) -> str:
        return JEL[self.allapot]

    @property
    def hiany(self) -> bool:
        return self.allapot in (HIANYZIK, LEJART, ROGZITENDO)


def _datum(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    return v if isinstance(v, date) else None


def fajl_datuma(f: Path) -> date:
    """Az irat napja: a fájlnév elején álló ÉÉÉÉHHNN dátum (a program így ment), ennek híján a módosítás napja."""
    m = re.match(r"(\d{4})(\d{2})(\d{2})_", f.name)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            pass
    return datetime.fromtimestamp(f.stat().st_mtime).date()


def nem_szukseges(szemely: dict) -> bool:
    return NEM_SZUKSEGES.casefold() in str(szemely.get("Megjegyzés") or "").casefold()


def _okmany_fajlok(mappa: Path, azonosito: str, nev: str) -> list[Path]:
    jel = um._osszevetheto(um.biztonsagos_nev(f"_{azonosito}_okmány_{nev}"))
    hely = mappa / um.ALMAPPA
    # a felülírás elkerülésekor kapott „_2” végződés is ugyanahhoz a személyhez tartozik
    return sorted(f for f in (hely.iterdir() if hely.is_dir() else [])
                  if f.is_file() and re.sub(r"_\d+$", "", um._osszevetheto(f.stem)).endswith(jel))


def ellenorzolista(mappa: Path | None, azonosito: str, szemelyek: list[dict], ma: date,
                   ugyfel: dict | None = None) -> list[Tetel]:
    """Az aláírt szerződés és adatlap, valamint személyenként az okmánymásolat és az érvényesség.

    Az aláírt adatlapnál a nyilvántartást is figyelembe veszi (``ugyfel``: az Ügyfelek lap sora): a régi
    ügyfeleknél az adatlap a program előtt, más néven vagy más helyre érkezett. Ha az „Adatlap helye”
    létező fájl, a tétel megvan; ha a nyilvántartás szerint visszaérkezett, de a fájl nem található,
    külön állapotot kap (nem hiány, és nem kerül az ügyfélnek szóló emlékeztetőbe).
    """
    ugyfel = ugyfel or {}
    tetelek = []
    alairt = sorted(f for f in ((mappa / um.SZERZODES_MAPPA).iterdir()
                                if mappa and (mappa / um.SZERZODES_MAPPA).is_dir() else [])
                    if f.is_file() and f"_{azonosito}_{ALAIRT_JEL}" in f.name)
    hely = str(ugyfel.get("Adatlap helye (fájl)") or "").strip().strip('"')
    if hely and Path(hely).is_file() and all(Path(hely).resolve() != f.resolve() for f in alairt):
        alairt.append(Path(hely))
    visszaerkezett = _datum(ugyfel.get("Aláírt adatlap visszaérkezett"))
    kikuldve = _datum(ugyfel.get("Adatlap kiküldve"))
    if kikuldve and visszaerkezett and adatlapra_var(kikuldve, visszaerkezett):
        # meglévő ügyfélnek újra kiküldött adatlap: csak a kiküldés óta érkezett aláírt példány számít
        alairt = [f for f in alairt if fajl_datuma(f) >= kikuldve]
        if alairt:
            tetelek.append(Tetel("Aláírt szerződés és adatlap", MEGVAN, alairt))
        else:
            tetelek.append(Tetel("Aláírt szerződés és adatlap", HIANYZIK, [],
                                 f"új adatlap kiküldve: {kikuldve:%Y.%m.%d.}; "
                                 f"az előző visszaérkezett: {visszaerkezett:%Y.%m.%d.}"))
    elif alairt:
        tetelek.append(Tetel("Aláírt szerződés és adatlap", MEGVAN, alairt))
    elif visszaerkezett:
        tetelek.append(Tetel("Aláírt szerződés és adatlap", NYILVANTARTAS_SZERINT, [],
                             f"visszaérkezett: {visszaerkezett:%Y.%m.%d.}" + (f"; helye: {hely}" if hely else "")))
    else:
        tetelek.append(Tetel("Aláírt szerződés és adatlap", HIANYZIK, []))
    for s in szemelyek:
        nev = str(s.get("Név") or "")
        cim = f"Okmánymásolat – {nev}" + (f" ({s['Szerep']})" if s.get("Szerep") else "")
        if nem_szukseges(s):
            tetelek.append(Tetel(cim, NEM_KELL, [], szemely_azon=s.get("Személy-azonosító"), szemely_nev=nev))
            continue
        fajlok = _okmany_fajlok(mappa, azonosito, nev) if mappa else []
        lejar = _datum(s.get("Okmány érvényessége"))
        tipus = s.get("Okmány típusa")
        megj = ", ".join(x for x in (tipus or "", f"érvényes: {lejar:%Y.%m.%d.}" if lejar else "") if x)
        if not fajlok:
            allapot = HIANYZIK
        elif lejar and lejar < ma:
            allapot = LEJART
        elif not lejar or not tipus:
            allapot, megj = ROGZITENDO, "az okmány típusa vagy érvényessége nincs rögzítve"
        elif (lejar - ma).days <= FIGYELMEZTETESI_NAPOK:
            allapot = HAMAROSAN
        else:
            allapot = MEGVAN
        tetelek.append(Tetel(cim, allapot, fajlok, megj, s.get("Személy-azonosító"), nev))
    return tetelek


def hianytalan(tetelek: list[Tetel]) -> bool:
    return not any(t.hiany for t in tetelek)


# ---------------------------------------------------------------------- emlékeztető (⑨)
def hianyzo_tetelek(tetelek: list[Tetel]) -> list[str]:
    """A hiányzó (vagy lejárt) tételek az ügyfélnek szóló megfogalmazásban."""
    hianyok = []
    for t in tetelek:
        if t.allapot == HIANYZIK and not t.szemely_nev:
            hianyok.append("az aláírt keretszerződés és ügyfél-átvilágítási adatlap")
        elif t.allapot == HIANYZIK:
            hianyok.append(f"{t.szemely_nev} {OKMANYMASOLAT}")
        elif t.allapot == LEJART:
            hianyok.append(f"{t.szemely_nev} {OKMANYMASOLAT} (a korábban megküldött okmány lejárt)")
    return hianyok


def emlekezteto(ugyfelnev: str, tetelek: list[Tetel], felado: str = "",
                level_mappa: Path | None = None) -> tuple[str, str]:
    """Az emlékeztető tárgya és szövege a hiányzó tételek listájával (tervezet, a program nem küldi el).
    A szöveg a ``levelek/emlekezteto.txt`` fájlból jön (szerkeszthető)."""
    from . import levelek
    sorok = "\n".join(f"- {h}" for h in hianyzo_tetelek(tetelek))
    lv = levelek.kitolt(levelek.EMLEKEZTETO, level_mappa, **{"ügyfél": ugyfelnev, "hiánylista": sorok,
                                                             "feladó": felado})
    return lv.targy, lv.szoveg


def eml(targy: str, szoveg: str, cimzett: str = "", masolat: str = "") -> bytes:
    """Outlook-piszkozat (.eml, X-Unsent: 1) – lásd ``levelek.eml``."""
    from . import levelek
    return levelek.eml(targy, szoveg, cimzett, masolat)


def emailcimek(nyilvantartas: Path, ugyfel: str) -> list[str]:
    """Az ügyfél személyeinek e-mail-címe a Kapcsolattartás lapról.

    A Kapcsolattartás lap soronként a Személyek lapot tükrözi (ezért nem szabad rendezni),
    így az ügyfél személyeinek sorában álló címeket vesszük. Ideiglenes másolatból olvas.
    """
    import shutil
    import tempfile
    import warnings

    import openpyxl

    with tempfile.TemporaryDirectory() as d:
        masolat = Path(d) / "nyt.xlsx"
        shutil.copy2(nyilvantartas, masolat)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            wb = openpyxl.load_workbook(masolat, read_only=True)
        try:
            sz, kt = wb["Személyek"], wb["Kapcsolattartás"]
            fej_sz = [c.value for c in next(sz.iter_rows(min_row=3, max_row=3))]
            fej_kt = [c.value for c in next(kt.iter_rows(min_row=3, max_row=3))]
            b, e = fej_sz.index("Ügyfél-azonosító"), fej_kt.index("E-mail")
            sorok = [r[b].value if len(r) > b else None for r in sz.iter_rows(min_row=4)]
            cimek = [r[e].value if len(r) > e else None for r in kt.iter_rows(min_row=4)]
        finally:
            wb.close()
    return [str(c).strip() for u, c in zip(sorok, cimek) if u == ugyfel and c and "@" in str(c)]
