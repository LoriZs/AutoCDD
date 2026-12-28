"""Az ellenőrző nézet (③/b) adatai: a kinyert mezők táblázatos alakja és a javítások.

Minden sor egy kinyert mezőre mutat (objektum + attribútum), így a javítás közvetlenül
a kinyert adatba kerül vissza, és onnan a szokásos leképezéssel (``atvetel``) a
nyilvántartásba. A forráshely (oldal, téglalap) a javítás után is megmarad.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

from .forraskep import CEGKIVONAT, TTNY
from .kinyeres.modellek import Cegkivonat, Mezo, TtnyLekerdezes
from .nyilvantartas import atvetel
from .nyilvantartas.excel import _azonos

CEGADATOK, VEZETOK, TTNY_ADATOK, TULAJDONOSOK = ("Cégadatok", "Vezető tisztségviselők", "TTNY-lekérdezés",
                                               "Tényleges tulajdonosok (TTNY)")
TULAJDONOS_OSZLOP = "Tényleges tulajdonos(ok) a TTNY szerint (név, arány)"


@dataclass
class Adatsor:
    kulcs: str
    forras: str  # „cégkivonat” vagy „TTNY”
    csoport: str
    megnevezes: str
    obj: object  # a mezőt tartalmazó objektum
    attr: str
    kinyert: str | None  # a javítás előtti érték
    fejlec: str | None = None  # az Ügyfelek lap megfelelő oszlopa
    szemely: bool = False  # név-sor a Személyek laphoz

    @property
    def mezo(self) -> Mezo | None:
        return getattr(self.obj, self.attr)

    @property
    def ertek(self) -> str | None:
        m = self.mezo
        return m.ertek if m and m.ertek else None

    @property
    def javitott(self) -> bool:
        return (self.ertek or "") != (self.kinyert or "")

    def beallit(self, ertek: str | None) -> None:
        """Javítás: az érték cseréje a forráshely megtartásával (üres érték = a mező törlése)."""
        ertek = re.sub(r"\s+", " ", ertek or "").strip() or None
        regi = self.mezo
        if ertek is None:
            setattr(self.obj, self.attr, None)
        elif regi is not None:
            setattr(self.obj, self.attr, Mezo(ertek, regi.oldal, regi.teglalap))
        else:
            setattr(self.obj, self.attr, Mezo(ertek, 0, (0, 0, 0, 0)))  # forráshely nélkül


def adatsorok(ck: Cegkivonat | None, ttny: TtnyLekerdezes | None) -> list[Adatsor]:
    sorok: list[Adatsor] = []

    def sor(forras, csoport, megnevezes, obj, attr, fejlec=None, szemely=False, kulcs=None):
        m = getattr(obj, attr)
        sorok.append(Adatsor(kulcs or f"{forras}.{csoport}.{megnevezes}", forras, csoport, megnevezes, obj, attr,
                             m.ertek if m else None, fejlec, szemely))

    if ck is not None:
        for megn, attr, fejlec in (("Cégnév", "nev", "Név / cégnév"), ("Rövidített név", "rovid_nev", "Rövidített név"),
                                   ("Cégforma", "cegforma", "Cégforma"),
                                   ("Cégjegyzékszám", "cegjegyzekszam", "Cégjegyzékszám / nyilvántartási szám"),
                                   ("Adószám", "adoszam", "Adószám"), ("Székhely", "szekhely", "Székhely")):
            sor(CEGKIVONAT, CEGADATOK, megn, ck, attr, fejlec)
        for i, t in enumerate(ck.telephelyek, 1):
            sor(CEGKIVONAT, CEGADATOK, f"Telephely ({i}.)", t, "cim", "Telephely(ek)")
        fo = ck.fotevekenyseg
        if fo is not None:
            sor(CEGKIVONAT, CEGADATOK, "Főtevékenység – TEÁOR", fo, "teaor", "Főtevékenység (TEÁOR)")
            sor(CEGKIVONAT, CEGADATOK, "Főtevékenység – megnevezés", fo, "megnevezes", "Főtevékenység (TEÁOR)")
        sor(CEGKIVONAT, CEGADATOK, "Hatályos adatok napja", ck, "hatalyos_datum", "Cégkivonat hatálya")
        sor(CEGKIVONAT, CEGADATOK, "A kivonat elkészült", ck, "keszult")
        for i, v in enumerate(ck.vezetok, 1):
            sor(CEGKIVONAT, VEZETOK, f"{i}. név", v, "nev", szemely=True)
            sor(CEGKIVONAT, VEZETOK, f"{i}. tisztség", v, "tisztseg")
    if ttny is not None:
        sor(TTNY, TTNY_ADATOK, "Lekérdezés időpontja", ttny, "idopont", "TTNY-lekérdezés ideje")
        sor(TTNY, TTNY_ADATOK, "Bekérdezés-azonosító", ttny, "azonosito", "TTNY bekérdezés-azonosító")
        sor(TTNY, TTNY_ADATOK, "Ügyiratszám", ttny, "ugyiratszam", "TTNY ügyiratszám")
        a = ttny.adatszolgaltato
        sor(TTNY, TTNY_ADATOK, "Adatszolgáltató neve", a, "nev")
        sor(TTNY, TTNY_ADATOK, "Adatszolgáltató cégjegyzékszáma", a, "cegjegyzekszam")
        sor(TTNY, TTNY_ADATOK, "Adatszolgáltató adószáma", a, "adoszam")
        for i, tu in enumerate(ttny.tulajdonosok, 1):
            sor(TTNY, TULAJDONOSOK, f"{i}. név", tu, "viselt_nev", TULAJDONOS_OSZLOP, szemely=True)
            sor(TTNY, TULAJDONOSOK, f"{i}. érdekeltség jellege", tu, "erdekeltseg_jellege")
            sor(TTNY, TULAJDONOSOK, f"{i}. érdekeltség mértéke", tu, "erdekeltseg_merteke", TULAJDONOS_OSZLOP)
            sor(TTNY, TULAJDONOSOK, f"{i}. állampolgárság", tu, "allampolgarsag")
    return sorok


def javitasok(sorok: list[Adatsor]) -> list[tuple[str, str, str | None, str | None]]:
    """(forrás, mező, kinyert, javított) a Változásnaplóhoz."""
    return [(s.forras, f"{s.csoport}: {s.megnevezes}", s.kinyert, s.ertek) for s in sorok if s.javitott]


# ---------------------------------------------------------------------- összevetés a nyilvántartással
def uj_ugyfeladatok(ck: Cegkivonat | None, ttny: TtnyLekerdezes | None, ma: date) -> dict[str, object]:
    """Az Ügyfelek lapra kerülő értékek (fejléc → érték) a jelenlegi (javított) adatokból."""
    adatok: dict[str, object] = {}
    if ck is not None:
        adatok |= atvetel.ugyfel_adatok_cegkivonatbol(ck, ma)
    if ttny is not None:
        adatok |= atvetel.ugyfel_adatok_ttnybol(ttny)
    return adatok


def nyilvantartas_oszlopai(sorok: list[Adatsor], ck, ttny, ugyfel_sor: dict | None, szemelyek: list[dict],
                           ma: date) -> dict[str, tuple[str, bool]]:
    """Soronként (kulcs → (a nyilvántartás jelenlegi értéke szövegként, változik-e))."""
    uj = uj_ugyfeladatok(ck, ttny, ma)
    nevek = {_nev(s.get("Név")) for s in szemelyek}
    ki = {}
    for s in sorok:
        if s.szemely:
            if not s.ertek:
                ki[s.kulcs] = ("", False)
            elif _nev(s.ertek) in nevek:
                ki[s.kulcs] = ("meglévő személy", False)
            else:
                ki[s.kulcs] = ("új személy", True)
        elif s.fejlec:
            regi = (ugyfel_sor or {}).get(s.fejlec)
            ki[s.kulcs] = (szoveg(regi), not _azonos(regi, uj.get(s.fejlec)))
        else:
            ki[s.kulcs] = ("", False)
    return ki


def ugyfel_keresese(ugyfelek: list[dict], ck: Cegkivonat | None, ttny: TtnyLekerdezes | None) -> str | None:
    """Meglévő ügyfél a cégjegyzékszám, majd az adószám-törzsszám alapján (mint az ``atvesz``)."""
    cgj = _e(ck.cegjegyzekszam) if ck else (_e(ttny.adatszolgaltato.cegjegyzekszam) if ttny else None)
    ado = _e(ck.adoszam) if ck else (_e(ttny.adatszolgaltato.adoszam) if ttny else None)
    for fejlec, ertek, hossz in (("Cégjegyzékszám / nyilvántartási szám", cgj, None), ("Adószám", ado, 8)):
        cel = _szamjegyek(ertek)[:hossz]
        if not cel:
            continue
        for u in ugyfelek:
            if _szamjegyek(u.get(fejlec))[:hossz] == cel and u.get("Ügyfél-azonosító"):
                return u["Ügyfél-azonosító"]
    return None


def szoveg(v) -> str:
    if v in (None, ""):
        return ""
    if isinstance(v, datetime):
        return f"{v:%Y.%m.%d.}" if v.time() == datetime.min.time() else f"{v:%Y.%m.%d. %H:%M}"
    if isinstance(v, date):
        return f"{v:%Y.%m.%d.}"
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    return str(v)


def _e(m) -> str | None:
    return m.ertek if m is not None and m.ertek else None


def _szamjegyek(s) -> str:
    return re.sub(r"\D", "", str(s or ""))


def _nev(s) -> str:
    return atvetel._nev_kulcs(s)


# ---------------------------------------------------------------------- beolvasás
@dataclass
class Dokumentum:
    nev: str  # az eredeti fájlnév (csak a képernyőn jelenik meg)
    adat: bytes


def dokumentumok_beolvasasa(fajlok: list[tuple[str, bytes]]):
    """(fájlnév, tartalom) listából: (cégkivonat, TTNY, {típus: Dokumentum}, hibák).

    A típust a program a tartalom alapján ismeri fel. A kinyerők fájlutat várnak, ezért a
    tartalom ideiglenes fájlba kerül, amelyet a program utána töröl.
    """
    import os
    import tempfile

    from .forraskep import tipus_felismerese
    from .kinyeres.cegkivonat import kinyer_cegkivonat
    from .kinyeres.ttny import kinyer_ttny

    dok: dict[str, Dokumentum] = {}
    hibak: list[str] = []
    for nev, adat in fajlok:
        tipus = tipus_felismerese(adat)
        if tipus is None:
            hibak.append(f"„{nev}”: nem ismerhető fel sem cégkivonatként, sem TTNY-lekérdezésként.")
        elif tipus in dok:
            hibak.append(f"Két {tipus} érkezett („{dok[tipus].nev}”, „{nev}”); egyszerre csak egy dolgozható fel.")
        else:
            dok[tipus] = Dokumentum(nev, adat)
    if not dok and not hibak:
        hibak.append("Nem érkezett PDF.")
    kinyerok = {CEGKIVONAT: kinyer_cegkivonat, TTNY: kinyer_ttny}
    eredmeny = {}
    for tipus, d in dok.items():
        fd, ut = tempfile.mkstemp(suffix=".pdf")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(d.adat)
            eredmeny[tipus] = kinyerok[tipus](ut)
        except Exception as e:  # sérült vagy szokatlan PDF
            hibak.append(f"„{d.nev}”: a kinyerés nem sikerült ({e}).")
        finally:
            os.unlink(ut)
    return eredmeny.get(CEGKIVONAT), eredmeny.get(TTNY), dok, hibak


# ---------------------------------------------------------------------- korábbi javítások
def korabbi_javitasok_alkalmazasa(sorok: list[Adatsor], naplo: list[dict], ugyfel: str) -> int:
    """A Változásnaplóban rögzített kézi javítások ismételt alkalmazása ugyanarra a kinyert értékre.

    Ha az iratot a program újra beolvassa (pl. a szerződés újbóli elkészítéséhez), a korábbi
    ellenőrző nézetben végzett javítások ne vesszenek el. Csak akkor érvényes egy javítás,
    ha a kinyert érték ma is ugyanaz, mint a javításkor. Az alkalmazott javítás az új
    kinyert értéknek számít, ezért jóváhagyáskor nem naplózódik újra.
    """
    from .nyilvantartas.atvetel import JAVITAS_FORRAS, JAVITAS_LAP

    utolso: dict[tuple[str, str, str], str | None] = {}
    for n in naplo:  # a napló időrendben bővül: a későbbi bejegyzés felülírja a korábbit
        if n.get("Ügyfél-azonosító") != ugyfel or n.get("Lap") != JAVITAS_LAP:
            continue
        utolso[(str(n.get("Forrás") or ""), str(n.get("Mező") or ""), str(n.get("Régi érték") or ""))] = \
            n.get("Új érték")
    db = 0
    for s in sorok:
        kulcs = (JAVITAS_FORRAS.format(forras=s.forras), f"{s.csoport}: {s.megnevezes}", s.kinyert or "")
        if kulcs in utolso:
            s.beallit(None if utolso[kulcs] is None else str(utolso[kulcs]))
            s.kinyert = s.ertek
            db += 1
    return db
