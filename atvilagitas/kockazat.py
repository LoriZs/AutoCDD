"""Kockázati besorolás (⑥): a tényezőtáblázat beolvasása, előjelölés, javasolt szint, indoklástervezet.

A tényezők a ``kockazati_tenyezok.xlsx`` táblázatban vannak (lásd ``tenyezotabla``); itt csak a
besorolás **logikája** van:

* a kiindulás *átlagos*;
* bármely bejelölt (fennálló) aktív *magas* tényező esetén a javaslat *magas*;
* *alacsony* csak akkor javasolható, ha egy *alacsony-feltétel* teljesül, és nincs magas tényező;
* alacsony-feltételt a program soha nem jelöl elő, így magánszemélyt vagy kft.-t sem javasol
  automatikusan alacsonyba;
* a végső szintet a kijelölt vezető állapítja meg; az indoklás kötelező az első besorolásnál
  alacsony vagy magas szint esetén, minden változáskor, és ha a döntés eltér a javaslattól.
"""
from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import openpyxl

from . import tenyezotabla as tt

ALACSONY, ATLAGOS, MAGAS = "alacsony", "átlagos", "magas"
SZINTEK = [ALACSONY, ATLAGOS, MAGAS]
VEZETO_INDOKLASA = "[a kijelölt vezető indoklása]"  # a tervezetben: ezt a helyet ki kell tölteni

# Az EU- és EGT-tagállamok állampolgárságai (melléknévi alak). Ez nem szabályzati kérdés, ezért a kódban van;
# az ezen kívüli állampolgárság harmadik országbeli (a magas kockázatú listát a kijelölt vezető ellenőrzi).
EU_EGT = {
    "osztrák", "belga", "bolgár", "ciprusi", "cseh", "dán", "észt", "finn", "francia", "görög", "holland", "horvát",
    "ír", "lengyel", "lett", "litván", "luxemburgi", "magyar", "máltai", "német", "olasz", "portugál", "román",
    "spanyol", "svéd", "szlovák", "szlovén", "izlandi", "liechtensteini", "norvég",
}
CSAK_KAPCSOLATI_SZEREPEK = {"meghatalmazott", "kapcsolattartó"}


class TablaHiba(Exception):
    """A tényezőtáblázat hiányzik vagy hibás – a felhasználónak szóló, magyar nyelvű üzenet."""


@dataclass(frozen=True)
class Tenyezo:
    azonosito: str
    szoveg: str
    hatas: str  # tt.MAGAS / tt.ALACSONY_FELTETEL
    mikor: str  # tt.LETESITESKOR / tt.FENNALLAS_ALATT / tt.MINDKETTO
    forras: str = ""
    ettol: date | None = None
    eddig: date | None = None
    aktiv: bool = True
    automatikus: str = ""
    megjegyzes: str = ""

    def hatalyos(self, nap: date) -> bool:
        """Aktív, és a megadott napon hatályos (az üres dátum nem korlátoz)."""
        return self.aktiv and (self.ettol is None or self.ettol <= nap) and (self.eddig is None or nap <= self.eddig)

    @property
    def magas(self) -> bool:
        return self.hatas == tt.MAGAS


@dataclass
class Tenyezotabla:
    tenyezok: list[Tenyezo]
    parameterek: dict[str, object]
    szabalyzat_nev: str
    valtozat: str
    hatalybalepes: date | None
    ut: Path | None = None

    def ervenyes(self, nap: date) -> list[Tenyezo]:
        """A megadott napon megjelenítendő tényezők (aktív és hatályos), táblázatsorrendben."""
        return [t for t in self.tenyezok if t.hatalyos(nap)]

    def tenyezo(self, azonosito: str) -> Tenyezo | None:
        return next((t for t in self.tenyezok if t.azonosito == azonosito), None)

    def _egesz(self, nev: str, alap: int) -> int:
        try:
            return int(self.parameterek.get(nev, alap))
        except (TypeError, ValueError):
            return alap

    @property
    def felulvizsgalat_honap(self) -> int:
        return self._egesz(tt.P_FELULVIZSGALAT, 12)

    @property
    def elore_jelzes_nap(self) -> int:
        return self._egesz(tt.P_ELORE_JELZES, 30)

    @property
    def megnevezes(self) -> str:
        return f"{self.szabalyzat_nev}, {self.valtozat} változat"


# ---------------------------------------------------------------------- beolvasás
def _datum(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str) and (m := re.fullmatch(r"\s*(\d{4})[.\-]\s*(\d{1,2})[.\-]\s*(\d{1,2})\.?\s*", v)):
        return date(int(m[1]), int(m[2]), int(m[3]))
    if v in (None, "") or (isinstance(v, str) and not v.strip()):
        return None
    raise ValueError(v)


def _sz(v) -> str:
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def betolt(ut: str | Path) -> Tenyezotabla:
    """A tényezőtáblázat beolvasása és ellenőrzése. A fájl módosításakor újraolvas (nem kell újraindítás)."""
    ut = Path(ut)
    if not ut.is_file():
        raise TablaHiba(f"A kockázati tényezők táblázata nem található: {ut}")
    return _betolt(str(ut), ut.stat().st_mtime_ns)


@lru_cache(maxsize=8)
def _betolt(ut: str, _mtime: int) -> Tenyezotabla:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            wb = openpyxl.load_workbook(ut, data_only=True, read_only=True)
    except PermissionError:
        raise TablaHiba("A kockázati tényezők táblázata nem olvasható (talán nyitva van). Kérem, zárja be.") from None
    except Exception:
        raise TablaHiba(f"A kockázati tényezők táblázata nem nyitható meg Excel-munkafüzetként: {ut}") from None
    try:
        hianyzo_lap = [l for l in (tt.TENYEZOK_LAP, tt.PARAMETEREK_LAP, tt.SZABALYZAT_LAP) if l not in wb.sheetnames]
        if hianyzo_lap:
            raise TablaHiba("A kockázati tényezők táblázatából hiányzik a(z) " + ", ".join(
                f"„{l}”" for l in hianyzo_lap) + " lap.")
        tenyezok = _tenyezok(list(wb[tt.TENYEZOK_LAP].iter_rows(values_only=True)))
        parameterek = {_sz(s[0]): s[1] for s in wb[tt.PARAMETEREK_LAP].iter_rows(min_row=2, values_only=True)
                       if s and s[0]}
        szab = {_sz(s[0]).casefold(): s[1] for s in wb[tt.SZABALYZAT_LAP].iter_rows(min_row=2, values_only=True)
                if s and len(s) > 1 and s[0]}
    finally:
        wb.close()
    valtozat = szab.get(tt.SZ_VALTOZAT.casefold())
    if isinstance(valtozat, datetime):  # ha az Excel dátummá alakította
        valtozat = f"{valtozat:%Y.%m.%d}"
    if not _sz(valtozat):
        raise TablaHiba("A „Szabályzat” lapon nincs megadva a változat.")
    try:
        hataly = _datum(szab.get(tt.SZ_HATALY.casefold()))
    except ValueError:
        raise TablaHiba("A „Szabályzat” lapon a hatálybalépés napja nem dátum.") from None
    return Tenyezotabla(tenyezok, parameterek, _sz(szab.get(tt.SZ_NEV.casefold())) or "Pmt.-szabályzat",
                        _sz(valtozat), hataly, Path(ut))


def _tenyezok(sorok: list[tuple]) -> list[Tenyezo]:
    if not sorok:
        raise TablaHiba("A „Tényezők” lap üres.")
    fej = {_sz(v).casefold(): i for i, v in enumerate(sorok[0]) if v}
    hiany = [h for h in tt.TENYEZO_FEJLECEK if h.casefold() not in fej]
    if hiany:
        raise TablaHiba("A „Tényezők” lapon hiányzik az oszlop: " + ", ".join(f"„{h}”" for h in hiany) + ".")

    def ertek(sor, h):
        i = fej[h.casefold()]
        return sor[i] if i < len(sor) else None

    ki, hibak, latott = [], [], set()
    for n, sor in enumerate(sorok[1:], start=2):
        azon = _sz(ertek(sor, tt.AZONOSITO))
        if not azon and not _sz(ertek(sor, tt.SZOVEG)):
            continue  # üres sor
        hely = f"{n}. sor ({azon or 'azonosító nélkül'})"
        hatas, mikor = _sz(ertek(sor, tt.HATAS)).lower(), _sz(ertek(sor, tt.MIKOR)).lower()
        aktiv, auto = _sz(ertek(sor, tt.AKTIV)).lower(), _sz(ertek(sor, tt.AUTOMATIKUS)).lower()
        if not azon:
            hibak.append(f"{hely}: hiányzik az azonosító")
        elif azon in latott:
            hibak.append(f"{hely}: az azonosító többször szerepel")
        latott.add(azon)
        if not _sz(ertek(sor, tt.SZOVEG)):
            hibak.append(f"{hely}: hiányzik a tényező szövege")
        if hatas not in tt.HATASOK:
            hibak.append(f"{hely}: a hatás „{tt.MAGAS}” vagy „{tt.ALACSONY_FELTETEL}” lehet")
        if mikor not in tt.MIKOROK:
            hibak.append(f"{hely}: a „Mikor vizsgálandó” értéke: " + " / ".join(tt.MIKOROK))
        if aktiv not in (tt.IGEN, tt.NEM, ""):
            hibak.append(f"{hely}: az „Aktív” értéke igen vagy nem lehet")
        if auto and auto not in tt.AUTOMATIKUS_ERTEKEK:
            hibak.append(f"{hely}: ismeretlen automatikus előjelölés: „{auto}”")
        try:
            ettol, eddig = _datum(ertek(sor, tt.ETTOL)), _datum(ertek(sor, tt.EDDIG))
        except ValueError:
            hibak.append(f"{hely}: a hatályossági dátum nem dátum")
            ettol = eddig = None
        ki.append(Tenyezo(azon, _sz(ertek(sor, tt.SZOVEG)), hatas, mikor, _sz(ertek(sor, tt.FORRAS)), ettol, eddig,
                          aktiv != tt.NEM, auto, _sz(ertek(sor, tt.MEGJEGYZES))))
    if hibak:
        raise TablaHiba("A kockázati tényezők táblázata hibás:\n- " + "\n- ".join(hibak[:15]))
    return ki


# ---------------------------------------------------------------------- csoportok a képernyőhöz
@dataclass
class Csoport:
    cim: str
    tenyezok: list[Tenyezo]


def csoportok(tenyezok: list[Tenyezo], felulvizsgalat: bool) -> list[Csoport]:
    """A megjelenítendő csoportok. Első besorolásnál a létesítéskori, felülvizsgálatkor a fennállás alatti
    tényezők állnak elöl; a másik kör is látszik (felülvizsgálatkor pl. a kiemelt közszereplő)."""
    alacsony = [t for t in tenyezok if not t.magas]
    letes = [t for t in tenyezok if t.magas and t.mikor in (tt.LETESITESKOR, tt.MINDKETTO)]
    fenn = [t for t in tenyezok if t.magas and t.mikor == tt.FENNALLAS_ALATT]
    if felulvizsgalat:
        fenn = [t for t in tenyezok if t.magas and t.mikor in (tt.FENNALLAS_ALATT, tt.MINDKETTO)]
        letes = [t for t in tenyezok if t.magas and t.mikor == tt.LETESITESKOR]
        sor = [Csoport("Magas kockázati tényezők – az üzleti kapcsolat fennállása alatt", fenn),
               Csoport("Magas kockázati tényezők – a létesítéskor vizsgáltak", letes)]
    else:
        sor = [Csoport("Magas kockázati tényezők – az üzleti kapcsolat létesítésekor", letes),
               Csoport("Magas kockázati tényezők – csak az üzleti kapcsolat fennállása alatt", fenn)]
    return [c for c in sor + [Csoport("Az alacsony kategória feltételei", alacsony)] if c.tenyezok]


# ---------------------------------------------------------------------- előjelölés az adatokból
@dataclass
class Elojeloles:
    jelolt: dict[str, str] = field(default_factory=dict)  # azonosító → az előjelölés oka
    figyelmeztetesek: list[str] = field(default_factory=list)


def _allampolgarsagok(v) -> list[str]:
    return [r.strip().lower() for r in re.split(r"[,;/]| és ", str(v or "")) if r.strip()]


def harmadik_orszagbeli(szemely: dict) -> list[str]:
    """A személy nem EU/EGT-állampolgárságai (üres lista: nincs ilyen, vagy nincs adat)."""
    return [a for a in _allampolgarsagok(szemely.get("Állampolgárság")) if a not in EU_EGT]


def _erintett(szemely: dict) -> bool:
    """A döntéshozói vagy tulajdonosi szerkezetbe tartozik-e (a csak meghatalmazott, kapcsolattartó nem)."""
    szerepek = {s.strip().lower() for s in str(szemely.get("Szerep") or "").split(";") if s.strip()}
    return not szerepek or not szerepek <= CSAK_KAPCSOLATI_SZEREPEK


def elojelol(tenyezok: list[Tenyezo], ugyfel: dict, szemelyek: list[dict],
             korabbi: list[str] | None = None) -> Elojeloles:
    """Az adatokból adódó tényezők előjelölése. ``korabbi``: a legutóbbi besorolásnál fennállt tényezők
    (None: első besorolás). Első besorolásnál a csak „fennállás alatt” vizsgálandó tényezőt nem jelöli elő;
    felülvizsgálatkor a létesítéskorit igen (pl. a kiemelt közszereplő besorolása nem változik)."""
    elso = korabbi is None
    e = Elojeloles()
    kozszereplok = [s.get("Név") for s in szemelyek if str(s.get("Kiemelt közszereplő (nyilatkozat alapján)")
                                                           or "").strip().lower() == "igen"]
    nincs_nyilatkozat = [s.get("Név") for s in szemelyek if _erintett(s)
                         and not str(s.get("Kiemelt közszereplő (nyilatkozat alapján)") or "").strip()]
    harmadik = [(s.get("Név"), ", ".join(h)) for s in szemelyek if _erintett(s) and (h := harmadik_orszagbeli(s))]
    nincs_allampolg = [s.get("Név") for s in szemelyek if _erintett(s) and not s.get("Állampolgárság")]
    szankcio = str(ugyfel.get("Szankciós találat") or "").strip().lower() == "igen"
    nonprofit = bool(re.search(r"nonprofit|egyesület|alapítvány|egyház", " ".join(
        str(ugyfel.get(k) or "") for k in ("Cégforma", "Név / cégnév")), re.I))

    for t in tenyezok:
        ok = None
        if elso and t.mikor == tt.FENNALLAS_ALATT:
            pass
        elif t.automatikus == tt.AUTO_KOZSZEREPLO and kozszereplok:
            ok = "kiemelt közszereplő a nyilatkozat szerint: " + ", ".join(map(str, kozszereplok))
        elif t.automatikus == tt.AUTO_HARMADIK_ORSZAG and harmadik:
            ok = "nem EU/EGT-állampolgár: " + ", ".join(f"{n} ({a})" for n, a in harmadik)
        elif t.automatikus == tt.AUTO_SZANKCIO and szankcio:
            ok = "a nyilvántartásban szankciós találat szerepel"
        elif t.automatikus == tt.AUTO_NONPROFIT and nonprofit:
            e.figyelmeztetesek.append(f"Az ügyfél nonprofit szervezetnek tűnik: ellenőrizze a(z) {t.azonosito} "
                                      "tényezőt.")
        if ok:
            e.jelolt[t.azonosito] = "Előjelölve: " + ok + "."
        elif korabbi and t.azonosito in korabbi:
            e.jelolt[t.azonosito] = "Előjelölve: a legutóbbi besorolásnál fennállt."
    if nincs_nyilatkozat:
        e.figyelmeztetesek.append("A kiemelt közszereplői nyilatkozat hiányzik: " + ", ".join(map(str,
                                                                                                    nincs_nyilatkozat)))
    if nincs_allampolg:
        e.figyelmeztetesek.append("Az állampolgárság nincs megadva: " + ", ".join(map(str, nincs_allampolg)))
    return e


# ---------------------------------------------------------------------- javaslat, indoklás
def javaslat(tenyezok: list[Tenyezo], bejelolt: set[str]) -> str:
    fennallo = [t for t in tenyezok if t.azonosito in bejelolt]
    if any(t.magas for t in fennallo):
        return MAGAS
    if any(not t.magas for t in fennallo):
        return ALACSONY
    return ATLAGOS


def indoklas_kotelezo(szint: str, korabbi_szint: str | None, javasolt: str) -> bool:
    """Első besorolásnál alacsony/magas szint, felülvizsgálatnál változás, illetve a javaslattól eltérő döntés."""
    if szint != javasolt:
        return True
    if not korabbi_szint:
        return szint in (ALACSONY, MAGAS)
    return szint != korabbi_szint


def indoklas_tervezet(szint: str, tenyezok: list[Tenyezo], bejelolt: set[str], javasolt: str) -> str:
    """Tervezet a bejelölt tényezőkből; ha a döntés eltér a javaslattól, helyet hagy a vezető indoklásának."""
    fennallo = [t for t in tenyezok if t.azonosito in bejelolt]
    magas = [t for t in fennallo if t.magas]
    alacsony = [t for t in fennallo if not t.magas]

    def felsorol(ts):
        return "; ".join(f"{t.azonosito}: {t.szoveg.rstrip('.')}" for t in ts)

    if szint == MAGAS and magas:
        szoveg = "Magas kockázati tényező áll fenn – " + felsorol(magas) + "."
    elif szint == ALACSONY and alacsony and not magas:
        szoveg = "Az alacsony kategória feltétele teljesül – " + felsorol(alacsony) + "; magas kockázati tényező " \
                                                                                      "nem merült fel."
    elif szint == ATLAGOS and not magas and not alacsony:
        szoveg = "Az alacsony kategória feltétele nem teljesül, magas kockázati tényező nem merült fel."
    else:
        szoveg = ""
    if szint != javasolt:
        reszek = [f"A javasolt szint {javasolt}; a kijelölt vezető {szint} szintet állapított meg. "
                  f"{VEZETO_INDOKLASA}"]
        if magas and szint != MAGAS:
            reszek.append("Fennálló magas tényező: " + felsorol(magas) + ".")
        szoveg = " ".join(reszek + ([szoveg] if szoveg else []))
    return szoveg


def alacsony_figyelmeztetes(ugyfel: dict) -> str | None:
    """Magánszemély és kft. egyik szabályzat alacsony-listáján sem szerepel."""
    tipus = str(ugyfel.get("Ügyfél típusa") or "").lower()
    forma = str(ugyfel.get("Cégforma") or "")
    if tipus == "magánszemély":
        return "Magánszemély ügyfél nem szerepel az alacsony kategória feltételei között."
    if re.search(r"\bkft\b|korlátolt felelősségű", forma + " " + str(ugyfel.get("Név / cégnév") or ""), re.I):
        return "Korlátolt felelősségű társaság nem szerepel az alacsony kategória feltételei között."
    return None


def hianyzo_indoklas(indoklas: str) -> bool:
    return not indoklas.strip() or VEZETO_INDOKLASA in indoklas


# ---------------------------------------------------------------------- a korábbi besorolások
def tenyezo_azonositok(szoveg) -> list[str]:
    """A „Fennálló kockázati tényezők (azonosítók)” cella (vagy a Megjegyzés) azonosítói."""
    return re.findall(r"\b[A-ZÁÉ]{1,3}-\d{1,3}\b", str(szoveg or ""))
