"""A kinyert adatok szerkezete.

Minden mező (``Mezo``) az értéken kívül megjegyzi, hol található a PDF-ben
(oldalszám és téglalap). Ezt használja majd az ellenőrző nézet a forráshely
kiemeléséhez.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

# (x0, y0, x1, y1) pontban, az oldal bal felső sarkától mérve (PyMuPDF-koordináták)
Teglalap = tuple[float, float, float, float]


@dataclass
class Mezo:
    """Egy kinyert érték és a forráshelye."""

    ertek: str
    oldal: int  # 1-től számozva
    teglalap: Teglalap

    def __str__(self) -> str:
        return self.ertek

    def datum(self) -> date | None:
        """Dátum az érték elejéről; ha nem dátum, None.

        Elfogadott alakok: „2024.04.22”, „2024/04/22”, „2018. 06. 11.”, „2026. március 2.”.
        """
        s = self.ertek.strip()
        m = re.match(r"^(\d{4})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{1,2})", s)
        if m:
            return date(int(m[1]), int(m[2]), int(m[3]))
        m = re.match(r"^(\d{4})\.\s*([a-záéíóöőúüű]+)\s+(\d{1,2})\.", s.lower())
        if m and m[2] in MAGYAR_HONAPOK:
            return date(int(m[1]), MAGYAR_HONAPOK.index(m[2]) + 1, int(m[3]))
        return None

    def idopont(self) -> datetime | None:
        """„2026.03.20 10:15:44”, „2026. 03. 20. 10:15:44” vagy „2026/03/20 10:05:11” → datetime; különben None."""
        m = re.match(r"^(\d{4})\s*[./]\s*(\d{1,2})\s*[./]\s*(\d{1,2})\.?\s+(\d{1,2}):(\d{2})(?::(\d{2}))?",
                     self.ertek.strip())
        if not m:
            return None
        return datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(m[6] or 0))


MAGYAR_HONAPOK = ["január", "február", "március", "április", "május", "június",
                  "július", "augusztus", "szeptember", "október", "november", "december"]


def _ertek(m: Mezo | None) -> str | None:
    return m.ertek if m else None


@dataclass
class Adatszolgaltato:
    """A TTNY-lekérdezésben szereplő adatszolgáltató (az ügyfél cég)."""

    nev: Mezo | None = None
    rovid_nev: Mezo | None = None
    nemzeti_nyilvantartasi_szam: Mezo | None = None
    adoszam: Mezo | None = None
    cegjegyzekszam: Mezo | None = None
    cim: Mezo | None = None


@dataclass
class TenylegesTulajdonos:
    viselt_nev: Mezo | None = None
    szuletesi_nev: Mezo | None = None
    szuletesi_hely: Mezo | None = None
    szuletesi_ido: Mezo | None = None
    allampolgarsag: Mezo | None = None
    allampolgarsag_kod: Mezo | None = None
    erdekeltseg_jellege: Mezo | None = None
    erdekeltseg_merteke: Mezo | None = None
    cim: Mezo | None = None

    @property
    def jelleg_betujel(self) -> str | None:
        """A Pmt. 3. § 38. pontjának alpontja (pl. „a”) az érdekeltség jellegéből."""
        if not self.erdekeltseg_jellege:
            return None
        m = re.search(r"38\.\s*pont\s+([a-z])\)", self.erdekeltseg_jellege.ertek)
        return m[1] if m else None

    @property
    def mertek_szazalek(self) -> float | None:
        if not self.erdekeltseg_merteke:
            return None
        try:
            return float(self.erdekeltseg_merteke.ertek.replace("%", "").replace(",", ".").strip())
        except ValueError:
            return None


@dataclass
class TtnyLekerdezes:
    """A NAV TTNY-lekérdezés PDF-jéből kinyert adatok."""

    fajl: str
    felhasznalo: Mezo | None = None
    szerepkor: Mezo | None = None
    azonosito: Mezo | None = None
    idopont: Mezo | None = None
    ugyiratszam: Mezo | None = None
    vezetoi_utasitas: Mezo | None = None
    adatszolgaltato: Adatszolgaltato = field(default_factory=Adatszolgaltato)
    rogzites_datuma: Mezo | None = None
    beerkezes_idopontja: Mezo | None = None
    nyomtatvany: Mezo | None = None
    tulajdonosok: list[TenylegesTulajdonos] = field(default_factory=list)
    figyelmeztetesek: list[str] = field(default_factory=list)

    def mezok(self) -> dict[str, Mezo | None]:
        """Az összes mező lapos szótárban (pl. a megjelenítéshez és a méréshez).

        Kulcsok: „felhasznalo”, „adatszolgaltato.nev”, „tulajdonos[1].viselt_nev” stb.
        """
        ki: dict[str, Mezo | None] = {}
        for nev in ("felhasznalo", "szerepkor", "azonosito", "idopont", "ugyiratszam", "vezetoi_utasitas"):
            ki[nev] = getattr(self, nev)
        for nev, m in vars(self.adatszolgaltato).items():
            ki[f"adatszolgaltato.{nev}"] = m
        for nev in ("rogzites_datuma", "beerkezes_idopontja", "nyomtatvany"):
            ki[nev] = getattr(self, nev)
        for i, t in enumerate(self.tulajdonosok, start=1):
            for nev, m in vars(t).items():
                ki[f"tulajdonos[{i}].{nev}"] = m
        return ki

    def ertekek(self) -> dict[str, str | None]:
        return {k: _ertek(m) for k, m in self.mezok().items()}


# ---------------------------------------------------------------- cégkivonat

@dataclass
class Tevekenyseg:
    teaor: Mezo | None = None  # pl. „4690 '25”
    megnevezes: Mezo | None = None
    fotevekenyseg: Mezo | None = None  # a „Főtevékenység.” sor, ha van

    @property
    def fo(self) -> bool:
        return self.fotevekenyseg is not None


@dataclass
class VezetoTisztsegviselo:
    nev: Mezo | None = None
    anyja_neve: Mezo | None = None
    szuletesi_ido: Mezo | None = None
    lakcim: Mezo | None = None
    adoazonosito_jel: Mezo | None = None
    kepviselet_modja: Mezo | None = None
    tisztseg: Mezo | None = None
    jogviszony_kezdete: Mezo | None = None


@dataclass
class Tag:
    """A cég tagja: természetes személy vagy cég (cégben cég szerkezet)."""

    nev: Mezo | None = None
    anyja_neve: Mezo | None = None  # csak természetes személynél
    szuletesi_ido: Mezo | None = None  # csak természetes személynél
    cim: Mezo | None = None  # lakcím vagy székhely
    cegjegyzekszam: Mezo | None = None  # csak cégnél
    euid: Mezo | None = None  # csak cégnél
    szavazati_tobbseg: Mezo | None = None  # „A szavazati jog mértéke meghaladja az 50%-ot.”
    # „A cég tagja e jogállását bizalmi vagyonkezelőként szerezte meg.” – a mondat csak akkor
    # szerepel, ha ez fennáll; a forráshely kiemeléséhez a teljes mondatot tároljuk.
    bizalmi_vagyonkezeles: Mezo | None = None
    tagsag_kezdete: Mezo | None = None

    @property
    def jogi_szemely(self) -> bool:
        return self.cegjegyzekszam is not None or self.euid is not None

    @property
    def tobbsegi(self) -> bool:
        return self.szavazati_tobbseg is not None

    @property
    def bizalmi_vagyonkezelokent(self) -> bool:
        """Bizalmi vagyonkezelőként szerezte-e meg a tag a jogállását (a kivonat mondata alapján)."""
        return self.bizalmi_vagyonkezeles is not None


@dataclass
class Telephely:
    """Telephely (6. rovat) vagy fióktelep (7. rovat)."""

    cim: Mezo | None = None


@dataclass
class Bankszamla:
    szamlaszam: Mezo | None = None
    nyitas_datuma: Mezo | None = None
    kezelo: Mezo | None = None


@dataclass
class Cegkivonat:
    """Az e-cegjegyzek.hu „Tárolt cégkivonat” PDF-jéből kinyert adatok."""

    fajl: str
    hatalyos_datum: Mezo | None = None  # a bevezető mondatból: „… napján hatályos adatai”
    keszult: Mezo | None = None  # a kivonat elkészítésének (letöltésének) időpontja
    cegjegyzekszam: Mezo | None = None
    cegforma: Mezo | None = None
    bejegyzes_datuma: Mezo | None = None
    nev: Mezo | None = None
    rovid_nev: Mezo | None = None
    szekhely: Mezo | None = None
    telephelyek: list[Telephely] = field(default_factory=list)  # 6. rovat (nem minden cégnek van)
    fioktelepek: list[Telephely] = field(default_factory=list)  # 7. rovat (nem minden cégnek van)
    letesito_okirat_kelte: Mezo | None = None
    tevekenysegek: list[Tevekenyseg] = field(default_factory=list)
    jegyzett_toke: Mezo | None = None
    toke_penznem: Mezo | None = None
    vezetok: list[VezetoTisztsegviselo] = field(default_factory=list)
    statisztikai_szamjel: Mezo | None = None
    adoszam: Mezo | None = None
    kozossegi_adoszam: Mezo | None = None
    adoszam_statusza: Mezo | None = None
    bankszamlak: list[Bankszamla] = field(default_factory=list)
    kezbesitesi_cim: Mezo | None = None
    email: Mezo | None = None
    cegbirosag: Mezo | None = None
    euid: Mezo | None = None
    tagok: list[Tag] = field(default_factory=list)
    figyelmeztetesek: list[str] = field(default_factory=list)

    LISTAK = {"telephelyek": "telephely", "fioktelepek": "fioktelep", "tevekenysegek": "tevekenyseg", "vezetok": "vezeto",
              "bankszamlak": "bankszamla", "tagok": "tag"}

    @property
    def fotevekenyseg(self) -> Tevekenyseg | None:
        return next((t for t in self.tevekenysegek if t.fo), None)

    def mezok(self) -> dict[str, Mezo | None]:
        """Az összes mező lapos szótárban; kulcsok pl. „nev”, „vezeto[1].lakcim”, „tag[2].euid”.

        A listaelemeknél csak a ténylegesen kinyert (nem üres) mezők szerepelnek,
        mert pl. a természetes személy tagnak nincs cégjegyzékszáma.
        """
        ki: dict[str, Mezo | None] = {}
        for nev, ertek in vars(self).items():
            if nev in ("fajl", "figyelmeztetesek"):
                continue
            if nev in self.LISTAK:
                for i, elem in enumerate(ertek, start=1):
                    for mnev, m in vars(elem).items():
                        if m is not None:
                            ki[f"{self.LISTAK[nev]}[{i}].{mnev}"] = m
            else:
                ki[nev] = ertek
        return ki

    def ertekek(self) -> dict[str, str | None]:
        return {k: _ertek(m) for k, m in self.mezok().items()}
