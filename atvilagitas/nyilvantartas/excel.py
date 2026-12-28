"""A nyilvántartás (v4 munkafüzet) biztonságos olvasása és írása.

Elvek:

* az oszlopokat a 3. sor **fejlécszövege** alapján keressük, nem betűjellel, így
  egy későbbi oszlopbeszúrás nem töri el a programot;
* írás előtt: zárolásellenőrzés (nyitva van-e az Excelben), módosításiidő-ellenőrzés
  (más nem írta-e közben), időbélyeges mentés a ``Mentések`` almappába;
* a Személyek lapot nem rendezzük, új személy mindig a lista végére kerül
  (a Kapcsolattartás lap soronként erre hivatkozik);
* minden módosítás bekerül a Változásnaplóba;
* az openpyxl betöltéskor eldobja a más lapra hivatkozó (x14) legördülő listákat,
  ezért mentés előtt az eredeti munkafüzet szabályai szerint
  visszaállítjuk őket, mentés után pedig ellenőrizzük;
* a képleteket az Excel számolja újra megnyitáskor (fullCalcOnLoad).
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import warnings
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

FEJLEC_SOR = 3
ELSO_ADATSOR = 4
MENTES_MAPPA = "Mentések"

# A munkafüzet legördülő listái: (lap, oszlopfejléc, forrás).
# Forrás: ("Értékkészletek", <az értékkészlet fejléce az 1. sorban>) vagy (<lap>, <oszlopfejléc>).
LEGORDULOK = [
    ("Ügyfelek", "Ügyfél típusa", ("Értékkészletek", "Ügyfél típusa")),
    ("Ügyfelek", "Szolgáltatás (szerződés tárgya)", ("Értékkészletek", "Szolgáltatás")),
    ("Ügyfelek", "Szerződés időtartama", ("Értékkészletek", "Szerződés időtartama")),
    ("Ügyfelek", "Eltérés a TTNY-től (Admin jelöli)", ("Értékkészletek", "Eltérés a TTNY-től")),
    ("Ügyfelek", "Szankciós találat", ("Értékkészletek", "Igen/nem")),
    ("Személyek", "Okmány típusa", ("Értékkészletek", "Okmány típusa")),
    ("Személyek", "Kiemelt közszereplő (nyilatkozat alapján)", ("Értékkészletek", "Igen/nem")),
    ("Kapcsolattartás", "Hírlevél", ("Értékkészletek", "Igen/nem")),
    ("Kockázati besorolások", "Megállapított kockázati szint", ("Értékkészletek", "Kockázati szint")),
    ("Kockázati besorolások", "Ügyfél-azonosító", ("Ügyfelek", "Ügyfél-azonosító")),
]


class NyilvantartasHiba(Exception):
    """A felhasználónak szóló, magyar nyelvű hiba (pl. a munkafüzet nyitva van)."""


def _kulcs(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


@dataclass
class Valtozas:
    ugyfel: str
    lap: str
    mezo: str
    regi: object
    uj: object
    forras: str


class Nyilvantartas:
    """Egy megnyitott munkafüzet. Használat::

        with Nyilvantartas.megnyit(ut, felhasznalo="Admin") as ny:
            ny.ugyfel_beallit("Ü-0001", {"Székhely": "…"}, forras="cégkivonat")
            ny.mentes()
    """

    def __init__(self, ut: Path, felhasznalo: str):
        self.ut = Path(ut)
        self.felhasznalo = felhasznalo
        self.valtozasok: list[Valtozas] = []
        zarolt = self.zarolt()
        if zarolt:
            raise NyilvantartasHiba(zarolt)
        self._mtime = self.ut.stat().st_mtime_ns
        with warnings.catch_warnings():  # „Data Validation extension is not supported” – ezt kezeljük
            warnings.simplefilter("ignore", UserWarning)
            self.wb = openpyxl.load_workbook(self.ut)
        self._oszlopok: dict[str, dict[str, int]] = {}

    @classmethod
    def megnyit(cls, ut, felhasznalo: str) -> "Nyilvantartas":
        return cls(Path(ut), felhasznalo)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.wb.close()

    # ------------------------------------------------------------------ ellenőrzések
    def zarolt(self) -> str | None:
        """Ha a munkafüzet nyitva van (pl. az Excelben), a hiba szövege; egyébként None."""
        if not self.ut.exists():
            return f"A nyilvántartás nem található: {self.ut}"
        if (self.ut.parent / f"~${self.ut.name}").exists():
            return "A nyilvántartás nyitva van az Excelben. Kérem, zárja be, és próbálja újra."
        try:
            with open(self.ut, "r+b"):
                pass
        except PermissionError:
            return "A nyilvántartást egy másik program használja. Kérem, zárja be, és próbálja újra."
        return None

    # ------------------------------------------------------------------ oszlopok
    def oszlop(self, lap: str, fejlec: str) -> int:
        """Az oszlop sorszáma (1-től) a 3. sor fejlécszövege alapján."""
        if lap not in self._oszlopok:
            ws = self.wb[lap]
            self._oszlopok[lap] = {_kulcs(c.value): c.column for c in ws[FEJLEC_SOR] if c.value}
        try:
            return self._oszlopok[lap][_kulcs(fejlec)]
        except KeyError:
            raise NyilvantartasHiba(f"A(z) „{lap}” lapon nincs „{fejlec}” fejlécű oszlop.") from None

    def van_oszlop(self, lap: str, fejlec: str) -> bool:
        try:
            self.oszlop(lap, fejlec)
            return True
        except NyilvantartasHiba:
            return False

    def _utolso_elokeszitett_sor(self, lap: str) -> int:
        return max(self.wb[lap].max_row, ELSO_ADATSOR)

    # ------------------------------------------------------------------ Ügyfelek
    def ugyfel_sora(self, azonosito: str) -> int | None:
        ws, k = self.wb["Ügyfelek"], self.oszlop("Ügyfelek", "Ügyfél-azonosító")
        for r in range(ELSO_ADATSOR, ws.max_row + 1):
            if ws.cell(r, k).value == azonosito:
                return r
        return None

    def ugyfel_keres(self, fejlec: str, ertek, normal=lambda x: x) -> str | None:
        """Az első ügyfél azonosítója, amelynek a megadott oszlopa (normalizálva) egyezik."""
        ws = self.wb["Ügyfelek"]
        k, a = self.oszlop("Ügyfelek", fejlec), self.oszlop("Ügyfelek", "Ügyfél-azonosító")
        cel = normal(ertek)
        for r in range(ELSO_ADATSOR, ws.max_row + 1):
            v = ws.cell(r, k).value
            if v not in (None, "") and normal(v) == cel and ws.cell(r, a).value:
                return ws.cell(r, a).value
        return None

    def uj_ugyfel_azonosito(self) -> str:
        return _kovetkezo(self._oszlop_ertekek("Ügyfelek", "Ügyfél-azonosító"), "Ü-")

    def ugyfel_beallit(self, azonosito: str, adatok: dict[str, object], forras: str) -> int:
        """Az ügyfél sorának kitöltése (ha nincs, új sor az első üres helyre). Visszaadja a sor számát."""
        ws = self.wb["Ügyfelek"]
        r = self.ugyfel_sora(azonosito)
        if r is None:
            r = self._elso_ures_sor("Ügyfelek", "Ügyfél-azonosító")
            self._beir("Ügyfelek", r, "Ügyfél-azonosító", azonosito, azonosito, forras)
        for fejlec, ertek in adatok.items():
            self._beir("Ügyfelek", r, fejlec, ertek, azonosito, forras)
        return r

    def ugyfel_ertek(self, azonosito: str, fejlec: str):
        r = self.ugyfel_sora(azonosito)
        return None if r is None else self.wb["Ügyfelek"].cell(r, self.oszlop("Ügyfelek", fejlec)).value

    # ------------------------------------------------------------------ Személyek
    def szemelyek(self, ugyfel: str) -> list[tuple[int, dict[str, object]]]:
        """Az ügyfél személyei: (sor, {fejléc: érték})."""
        ws = self.wb["Személyek"]
        fejlecek = {c.column: c.value for c in ws[FEJLEC_SOR] if c.value}
        b = self.oszlop("Személyek", "Ügyfél-azonosító")
        ki = []
        for r in range(ELSO_ADATSOR, ws.max_row + 1):
            if ws.cell(r, b).value == ugyfel:
                ki.append((r, {h: ws.cell(r, c).value for c, h in fejlecek.items()}))
        return ki

    def szemely_hozzaad(self, ugyfel: str, adatok: dict[str, object], forras: str) -> str:
        """Új személy a lista végére (a Személyek lapot nem rendezzük). Visszaadja az azonosítót."""
        azon = _kovetkezo(self._oszlop_ertekek("Személyek", "Személy-azonosító"), "SZ-")
        r = self._utolso_kitoltott_sor("Személyek", "Személy-azonosító") + 1
        self._beir("Személyek", r, "Személy-azonosító", azon, ugyfel, forras)
        self._beir("Személyek", r, "Ügyfél-azonosító", ugyfel, ugyfel, forras)
        for fejlec, ertek in adatok.items():
            self._beir("Személyek", r, fejlec, ertek, ugyfel, forras)
        return azon

    def szemely_beallit(self, sor: int, ugyfel: str, adatok: dict[str, object], forras: str) -> None:
        for fejlec, ertek in adatok.items():
            self._beir("Személyek", sor, fejlec, ertek, ugyfel, forras)

    def naplo(self, ugyfel: str, lap: str, mezo: str, regi, uj, forras: str) -> None:
        """Változásnapló-bejegyzés cellaírás nélkül (pl. a kinyert érték kézi javítása)."""
        self.valtozasok.append(Valtozas(ugyfel, lap, mezo, regi, uj, forras))

    # ------------------------------------------------------------------ belső írás
    def _beir(self, lap: str, sor: int, fejlec: str, ertek, ugyfel: str, forras: str) -> None:
        cella = self.wb[lap].cell(sor, self.oszlop(lap, fejlec))
        regi = cella.value
        if _azonos(regi, ertek):
            return
        cella.value = ertek
        self.valtozasok.append(Valtozas(ugyfel, lap, fejlec, regi, ertek, forras))

    def _oszlop_ertekek(self, lap: str, fejlec: str) -> list:
        ws, k = self.wb[lap], self.oszlop(lap, fejlec)
        return [ws.cell(r, k).value for r in range(ELSO_ADATSOR, ws.max_row + 1)]

    def _elso_ures_sor(self, lap: str, fejlec: str) -> int:
        for i, v in enumerate(self._oszlop_ertekek(lap, fejlec)):
            if v in (None, ""):
                return ELSO_ADATSOR + i
        return self.wb[lap].max_row + 1

    def _utolso_kitoltott_sor(self, lap: str, fejlec: str) -> int:
        ertekek = self._oszlop_ertekek(lap, fejlec)
        kitoltott = [i for i, v in enumerate(ertekek) if v not in (None, "")]
        return ELSO_ADATSOR + kitoltott[-1] if kitoltott else ELSO_ADATSOR - 1

    def _valtozasnaplo(self, ido: datetime) -> None:
        ws = "Változásnapló"
        r = self._utolso_kitoltott_sor(ws, "Időpont") + 1
        for v in self.valtozasok:
            for fejlec, ertek in (("Időpont", ido), ("Felhasználó", self.felhasznalo), ("Ügyfél-azonosító", v.ugyfel),
                                  ("Lap", v.lap), ("Mező", v.mezo), ("Régi érték", _szoveg(v.regi)),
                                  ("Új érték", _szoveg(v.uj)), ("Forrás", v.forras)):
                self.wb[ws].cell(r, self.oszlop(ws, fejlec)).value = ertek
            r += 1

    # ------------------------------------------------------------------ legördülők
    def legordulok_visszaallitasa(self) -> None:
        """A legördülő listák újbóli felvétele a LEGORDULOK szerint (a meglévők helyett)."""
        for lap in {l for l, _, _ in LEGORDULOK}:
            self.wb[lap].data_validations.dataValidation = []
        for lap, fejlec, (forras_lap, forras_fejlec) in LEGORDULOK:
            ws = self.wb[lap]
            oszl = get_column_letter(self.oszlop(lap, fejlec))
            tartomany = f"{oszl}{ELSO_ADATSOR}:{oszl}{self._utolso_elokeszitett_sor(lap)}"
            dv = DataValidation(type="list", formula1=self._forras_keplet(forras_lap, forras_fejlec), allow_blank=True,
                                showErrorMessage=True, errorTitle="Érvénytelen érték",
                                error="Válasszon a legördülő listából.")
            dv.add(tartomany)
            ws.add_data_validation(dv)

    def _forras_keplet(self, lap: str, fejlec: str) -> str:
        ws = self.wb[lap]
        if lap == "Értékkészletek":  # az értékkészletek fejléce az 1. sorban, értékei alatta
            oszl = next(c.column for c in ws[1] if _kulcs(c.value) == _kulcs(fejlec))
            n = sum(1 for r in range(2, ws.max_row + 1) if ws.cell(r, oszl).value not in (None, ""))
            betu = get_column_letter(oszl)
            return f"'{lap}'!${betu}$2:${betu}${n + 1}"
        betu = get_column_letter(self.oszlop(lap, fejlec))
        return f"'{lap}'!${betu}${ELSO_ADATSOR}:${betu}${self._utolso_elokeszitett_sor(lap)}"

    # ------------------------------------------------------------------ mentés
    def mentes(self, most: datetime | None = None) -> Path | None:
        """Mentés: biztonsági másolat, Változásnapló, legördülők, majd csere. Visszaadja a mentés útját."""
        if not self.valtozasok:
            return None
        zarolt = self.zarolt()
        if zarolt:
            raise NyilvantartasHiba(zarolt)
        if self.ut.stat().st_mtime_ns != self._mtime:
            raise NyilvantartasHiba("A nyilvántartást a beolvasás óta valaki módosította. A program nem írja "
                                    "felül; kérem, indítsa újra a műveletet.")
        most = most or datetime.now()
        mentes_ut = self.ut.parent / MENTES_MAPPA / f"{self.ut.stem}_{most:%Y%m%d_%H%M%S}{self.ut.suffix}"
        mentes_ut.parent.mkdir(exist_ok=True)
        shutil.copy2(self.ut, mentes_ut)

        self._valtozasnaplo(most.replace(microsecond=0))
        self.legordulok_visszaallitasa()
        self.wb.calculation.fullCalcOnLoad = True
        fd, ideiglenes = tempfile.mkstemp(suffix=".xlsx", dir=self.ut.parent)
        os.close(fd)
        try:
            self.wb.save(ideiglenes)
            hiany = legordulok_ellenorzese(Path(ideiglenes))
            if hiany:
                raise NyilvantartasHiba("A legördülő listák mentése nem sikerült: " + "; ".join(hiany))
            os.replace(ideiglenes, self.ut)
        finally:
            if os.path.exists(ideiglenes):
                os.remove(ideiglenes)
        self._mtime = self.ut.stat().st_mtime_ns
        self.valtozasok = []
        return mentes_ut


def legordulok_ellenorzese(ut: Path) -> list[str]:
    """Mentés utáni ellenőrzés: minden LEGORDULOK-elem megvan-e a fájlban. A hiányzók listája."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(ut)
    hiany = []
    for lap, fejlec, _ in LEGORDULOK:
        ws = wb[lap]
        oszl = next((c.column for c in ws[FEJLEC_SOR] if _kulcs(c.value) == _kulcs(fejlec)), None)
        betu = get_column_letter(oszl) if oszl else "?"
        ok = any(str(rng).startswith(f"{betu}{ELSO_ADATSOR}:") for dv in ws.data_validations.dataValidation
                 for rng in dv.sqref.ranges)
        if not ok:
            hiany.append(f"{lap} – {fejlec}")
    return hiany


def legordulok_szama(ut: Path) -> int:
    """A fájlban tárolt legördülő listák száma (szabványos és x14 formában együtt)."""
    with zipfile.ZipFile(ut) as z:
        return sum(z.read(n).decode("utf-8").count("<dataValidation ") + z.read(n).decode("utf-8").count(
            "<x14:dataValidation ") for n in z.namelist() if n.startswith("xl/worksheets/sheet"))


def _kovetkezo(ertekek, elotag: str) -> str:
    szamok = [int(m[1]) for v in ertekek if isinstance(v, str) and (m := re.match(rf"^{re.escape(elotag)}(\d+)$", v))]
    return f"{elotag}{(max(szamok) if szamok else 0) + 1:04d}"


def _azonos(a, b) -> bool:
    if isinstance(a, datetime) and not isinstance(b, datetime) and hasattr(b, "year"):
        return a.date() == b
    return a == b or (a in (None, "") and b in (None, ""))


def _szoveg(v) -> str | None:
    if v in (None, ""):
        return None  # üres cella marad
    if isinstance(v, datetime):
        return f"{v:%Y.%m.%d}" if v.time() == datetime.min.time() else f"{v:%Y.%m.%d %H:%M}"
    if hasattr(v, "year"):
        return f"{v:%Y.%m.%d}"
    return str(v)
