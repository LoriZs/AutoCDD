"""Közös PDF-olvasó eszközök a szabályalapú kinyeréshez.

A PDF szövegrétegét soronként olvassuk be koordinátákkal (PyMuPDF), majd két
elrendezést ismerünk fel:

* **soros mező:** „Címke: érték” egy sorban, vagy a címke után ugyanabban a
  magasságban, jobbra az érték;
* **rácscella:** félkövér címke, alatta ugyanabban az oszlopban az érték
  (mindkettő lehet többsoros).

A program a címkék szövege alapján keres, nem rögzített koordináták alapján,
így az elrendezés kisebb eltolódása nem zavarja.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from .modellek import Mezo, Teglalap

# A teljes dokumentumot egy függőleges szalagként kezeljük: y_globalis = oldalindex * OLDALKOZ + y
OLDALKOZ = 10_000.0
OSZLOP_TURES = 8.0  # ennyi ponton belüli bal szél = ugyanaz az oszlop
SORKOZ_MAX = 11.0  # egy cellán belül két sor teteje legfeljebb ennyire van egymástól
CIMKE_ERTEK_TAV_MAX = 20.0  # a címke alja és az érték teteje közötti legnagyobb távolság
SZAKASZ_RES = 0.2  # két szakasz közti rés (a sormagasság arányában), amely fölött szóköz kerül közéjük


@dataclass
class Szakasz:
    """Egy sor egy azonos formázású darabja (PyMuPDF „span”)."""

    szoveg: str
    teglalap: Teglalap
    felkover: bool


@dataclass
class Sor:
    oldal: int  # 1-től
    szakaszok: list[Szakasz]

    @property
    def szoveg(self) -> str:
        """A szakaszok szövege összefűzve.

        Egyes PDF-ekben (pl. a valódi cégkivonatban) az ő és ű betű külön
        szakaszban áll („következ” + „ő” + „k:”); ezeket szóköz nélkül fűzzük
        össze. Szóközt csak akkor teszünk közéjük, ha a két szakasz között
        látható rés van, és a szövegben nincs szóköz.
        """
        reszek: list[str] = []
        elozo: Szakasz | None = None
        for s in self.szakaszok:
            if (elozo is not None and reszek and not reszek[-1][-1:].isspace() and not s.szoveg[:1].isspace()
                    and s.teglalap[0] - elozo.teglalap[2] > SZAKASZ_RES * (s.teglalap[3] - s.teglalap[1])):
                reszek.append(" ")
            reszek.append(s.szoveg)
            elozo = s
        return normal_szokoz("".join(reszek))

    @property
    def teglalap(self) -> Teglalap:
        return egyesit([s.teglalap for s in self.szakaszok])

    @property
    def felkover(self) -> bool:
        return all(s.felkover for s in self.szakaszok if s.szoveg.strip())

    @property
    def y_globalis(self) -> float:
        return (self.oldal - 1) * OLDALKOZ + self.teglalap[1]


@dataclass
class Cella:
    """Egy oszlopban egymás alatt álló, azonos típusú (címke vagy érték) sorok csoportja."""

    sorok: list[Sor]
    cimke: bool = False  # címkecella-e (az értékcella nem)

    @property
    def szoveg(self) -> str:
        return normal_szokoz(" ".join(s.szoveg for s in self.sorok))

    @property
    def felkover(self) -> bool:
        return self.sorok[0].felkover

    @property
    def oldal(self) -> int:
        return self.sorok[0].oldal

    @property
    def teglalap(self) -> Teglalap:
        # Ha a cella oldalhatáron átnyúlik, csak az első oldalon lévő részt jelöljük.
        return egyesit([s.teglalap for s in self.sorok if s.oldal == self.oldal])

    @property
    def x0(self) -> float:
        return self.sorok[0].teglalap[0]

    @property
    def y_teteje(self) -> float:
        return self.sorok[0].y_globalis

    @property
    def y_alja(self) -> float:
        utolso = self.sorok[-1]
        return (utolso.oldal - 1) * OLDALKOZ + utolso.teglalap[3]

    def mezo(self) -> Mezo:
        return Mezo(self.szoveg, self.oldal, self.teglalap)


# Az ugyanúgy kinéző, de más kódú karakterek egységesítése: feltételes elválasztójel és nem
# szabványos kötőjelek („-”; a gondolatjel – marad), görög kérdőjel (egyes betűtípusoknál ez a „;”).
EGYSEGESITES = str.maketrans({"\u00ad": "-", "\u2010": "-", "\u2011": "-", "\u037e": ";"})


def normal_szokoz(s: str) -> str:
    """Egységes szóköz és egységes karakterek (lásd: EGYSEGESITES)."""
    return re.sub(r"\s+", " ", s.translate(EGYSEGESITES)).strip()


def kulcs(s: str) -> str:
    """Címkék összevetéséhez: kisbetű, egységes szóköz, záró kettőspont nélkül."""
    return normal_szokoz(s).rstrip(":").strip().lower()


def cimke_reszek(cimkek) -> set[str]:
    """A címkék szavanként képzett eleje- és végrészei (kulcs alakban).

    Többsoros címkénél egy-egy sor csak a címke része (pl. „Adatszolgáltató
    cégjegyzékszáma / nyilvántartási” + „száma”); így ezek is felismerhetők.
    """
    ki: set[str] = set()
    for c in cimkek:
        szavak = kulcs(c).split()
        for i in range(1, len(szavak) + 1):
            ki.add(" ".join(szavak[:i]))
            ki.add(" ".join(szavak[-i:]))
    return ki


def egyesit(tl: list[Teglalap]) -> Teglalap:
    return (min(t[0] for t in tl), min(t[1] for t in tl), max(t[2] for t in tl), max(t[3] for t in tl))


FELKOVER_BETUTIPUS = re.compile(r"bold|black|heavy|semibold|demi|,b$|-b$", re.I)


def felkover_e(szakasz: dict) -> bool:
    """Félkövér-e a PyMuPDF-szakasz.

    A PDF-ek egy része külön jelzőbittel jelöli a félkövér betűt, más része csak
    a betűtípus nevével (pl. „ABCDEF+Arial-BoldMT”); mindkettőt figyeljük.
    """
    return bool(szakasz.get("flags", 0) & 16) or bool(FELKOVER_BETUTIPUS.search(szakasz.get("font", "")))


def sorok_beolvasasa(pdf: str | Path, zaj_mintak: list[str]) -> list[Sor]:
    """A PDF összes szövegsora koordinátákkal, a zajnak minősülő sorok nélkül.

    ``zaj_mintak``: reguláris kifejezések; az ezekre illeszkedő teljes sorokat
    (pl. oldalszám, lábléc, vízjelszöveg) kihagyjuk.
    """
    zaj = [re.compile(m) for m in zaj_mintak]
    ki: list[Sor] = []
    with pymupdf.open(pdf) as doc:
        for i, oldal in enumerate(doc, start=1):
            for blokk in oldal.get_text("dict")["blocks"]:
                for sor in blokk.get("lines", []):
                    szakaszok = [
                        Szakasz(s["text"], tuple(s["bbox"]), felkover_e(s))
                        for s in sor["spans"]
                        if s["text"].strip()
                    ]
                    if not szakaszok:
                        continue
                    s = Sor(i, szakaszok)
                    if any(z.search(s.szoveg) for z in zaj):
                        continue
                    ki.append(s)
    ki.sort(key=lambda s: (s.y_globalis, s.teglalap[0]))
    return ki


def soros_mezok(sorok: list[Sor], cimkek: dict[str, str]) -> tuple[dict[str, Mezo], set[int]]:
    """„Címke: érték” mezők kinyerése.

    ``cimkek``: {kulcs(címke): mezőnév}. Visszaadja a talált mezőket és a
    felhasznált sorok indexét (ezeket a rácselemzés már nem használja).
    A címkét a szövege alapján ismerjük fel (a formázás, pl. félkövérség nem
    számít); a mező téglalapja a teljes sor, ezt a ``helyek_finomitasa`` szűkíti.
    """
    talalt: dict[str, Mezo] = {}
    felhasznalt: set[int] = set()
    for i, sor in enumerate(sorok):
        if ":" not in sor.szoveg:
            continue
        cimke, ertek = sor.szoveg.split(":", 1)
        if kulcs(cimke) not in cimkek:
            continue
        nev = cimkek[kulcs(cimke)]
        if ertek.strip():
            talalt[nev] = Mezo(normal_szokoz(ertek), sor.oldal, sor.teglalap)
        else:
            # az érték külön sorként, ugyanabban a magasságban, jobbra áll
            y = sor.teglalap[1]
            for j, masik in enumerate(sorok):
                if (j != i and masik.oldal == sor.oldal and abs(masik.teglalap[1] - y) < 2
                        and masik.teglalap[0] > sor.teglalap[2] and not masik.szoveg.endswith(":")):
                    talalt[nev] = Mezo(masik.szoveg, masik.oldal, masik.teglalap)
                    felhasznalt.add(j)
                    break
        felhasznalt.add(i)
    return talalt, felhasznalt


def cellak(sorok: list[Sor], cimke_e=None) -> list[Cella]:
    """A sorokat oszloponként cellákba csoportosítja, dokumentumsorrendben.

    ``cimke_e(sor) -> bool`` dönti el, hogy egy sor címke(rész)-e; alapértelmezés
    szerint a félkövér sor a címke. A cellahatárt a címke/érték váltás és a
    nagyobb sorköz jelzi.
    """
    cimke_e = cimke_e or (lambda s: s.felkover)
    oszlopok: list[list[Sor]] = []
    oszlop_x: list[float] = []
    for sor in sorok:
        x = sor.teglalap[0]
        for k, ox in enumerate(oszlop_x):
            if abs(x - ox) <= OSZLOP_TURES:
                oszlopok[k].append(sor)
                break
        else:
            oszlop_x.append(x)
            oszlopok.append([sor])

    ki: list[Cella] = []
    for oszlop in oszlopok:
        oszlop.sort(key=lambda s: s.y_globalis)
        aktualis: list[Sor] = []
        tipus = False
        for sor in oszlop:
            t = cimke_e(sor)
            if aktualis and (t != tipus or sor.y_globalis - aktualis[-1].y_globalis > SORKOZ_MAX):
                ki.append(Cella(aktualis, tipus))
                aktualis = []
            aktualis.append(sor)
            tipus = t
        if aktualis:
            ki.append(Cella(aktualis, tipus))
    ki.sort(key=lambda c: (c.y_teteje, c.x0))
    return ki


def cimke_ertek_parok(cellak_: list[Cella]) -> list[tuple[Cella, Cella | None]]:
    """Minden címkecellához megkeresi az alatta álló értékcellát.

    Dokumentumsorrendben adja vissza; ha egy címke alatt nincs érték (pl.
    szakaszcím), a pár második eleme None.
    """
    ki: list[tuple[Cella, Cella | None]] = []
    for c in cellak_:
        if not c.cimke:
            continue
        ertek = None
        for d in cellak_:
            if (d is not c and not d.cimke and abs(d.x0 - c.x0) <= OSZLOP_TURES
                    and 0 <= d.y_teteje - c.y_alja <= CIMKE_ERTEK_TAV_MAX):
                ertek = d
                break
        ki.append((c, ertek))
    return ki


def normal_cellak(sorok: list[Sor], kihagyott: set[int] = frozenset(), cimke_e=None) -> list[Cella]:
    """Kényelmi függvény: cellák a kihagyott sorok nélkül."""
    return cellak([s for i, s in enumerate(sorok) if i not in kihagyott], cimke_e)


# ---------------------------------------------------------------- rovatos dokumentumok (cégkivonat)

ROVATSZAM = re.compile(r"^(\d+)\.$")
TETELSZAM = re.compile(r"^(\d+)/(\d+)\.$")
# Ha a rovatszám és a cím, illetve a tételszám és a tartalom egy szövegsorba kerül
# (pl. böngészőből mentett PDF-nél): „13. A vezető …”, „13/1. Teszt Gábor …”
ROVATSZAM_CIMMEL = re.compile(r"^(\d+)\.\s+(\S.*)$")
TETELSZAM_TARTALOMMAL = re.compile(r"^(\d+)/(\d+)\.\s+(\S.*)$")


def _szetvalaszt(sor: Sor, eleje: str) -> Sor:
    """A sor szövegéből levágja az elejét (pl. „13/1. ”); a téglalap marad (a finomítás később szűkíti)."""
    maradek = sor.szoveg[len(eleje):].strip()
    return Sor(sor.oldal, [Szakasz(maradek, sor.teglalap, sor.felkover)])


@dataclass
class Tetel:
    """Egy rovat egy tétele (pl. 13/1.): tartalmi sorok és metaadatok."""

    szam: str  # pl. „13/1” vagy „1/–”, ha a rovatban nincs tételszám
    sorok: list[Sor]
    meta: dict[str, str]  # „A változás időpontja”, „Bejegyzés kelte”, „Közzétéve”, „Hatályos”


@dataclass
class Rovat:
    resz: str  # „I” vagy „II”
    szam: str  # pl. „13”
    cim: str
    tetelek: list[Tetel]

    @property
    def kulcs(self) -> str:
        return f"{self.resz}/{self.szam}"


META_CIMKEK = ("A változás időpontja", "Bejegyzés kelte", "Közzétéve", "Hatályos")


def _meta_bontas(szoveg: str) -> dict[str, str] | None:
    """Ha a sor metaadatsor (pl. „Bejegyzés kelte: 2018/06/14 Közzétéve: 2018/06/16”), szótárat ad."""
    if not szoveg.startswith(META_CIMKEK):
        return None
    minta = "|".join(re.escape(c) for c in META_CIMKEK)
    darabok = re.split(rf"({minta}):", szoveg)
    return {darabok[i]: darabok[i + 1].strip() for i in range(1, len(darabok) - 1, 2)}


def sorokba_rendez(sorok: list[Sor], tures: float = 2.0) -> list[list[Sor]]:
    """Az azonos magasságú sorokat (pl. rovatszám és rovatcím) egy „vizuális sorba” fogja, balról jobbra."""
    ki: list[list[Sor]] = []
    for s in sorted(sorok, key=lambda s: s.y_globalis):
        if ki and abs(s.y_globalis - ki[-1][0].y_globalis) <= tures:
            ki[-1].append(s)
        else:
            ki.append([s])
    for sor in ki:
        sor.sort(key=lambda s: s.teglalap[0])
    return ki


# Egy sorba vonandó: a kettősponttal záruló címke és a mellette álló érték
# („Cégforma:” | „Korlátolt felelősségű társaság”), illetve a TEÁOR-kód és a megnevezés.
OSSZEVONANDO_ELEJE = re.compile(r":$|^\d{4}\s*'\d{2}$")


def _osszevon(vsor: list[Sor]) -> list[Sor]:
    """Ha egy vizuális sor egy címkével (vagy TEÁOR-kóddal) kezdődik, a sor darabjait egy sorrá vonja össze."""
    if len(vsor) > 1 and OSSZEVONANDO_ELEJE.search(vsor[0].szoveg) and len({s.oldal for s in vsor}) == 1:
        return [Sor(vsor[0].oldal, [sz for s in vsor for sz in s.szakaszok])]
    return vsor


def rovatok_bontasa(sorok: list[Sor], resz_minta: re.Pattern, zaro_minta: re.Pattern) -> tuple[list[Rovat], list[Sor]]:
    """A dokumentum rovatokra és tételekre bontása.

    A rovatszám („13.”) és a tételszám („13/1.”) önálló, rövid sor; a rovatcím
    a rovatszámmal egy magasságban álló félkövér sor. A koordinátákat csak a
    sorok sorrendjéhez használjuk, így a margók eltolódása nem zavar.

    Visszaadja a rovatokat és a legelső rovat előtti sorokat (pl. bevezető mondat).
    """
    rovatok: list[Rovat] = []
    elotte: list[Sor] = []
    resz = ""
    tetel: Tetel | None = None
    for vsor in sorokba_rendez(sorok):
        elso = vsor[0].szoveg
        if zaro_minta.search(elso):
            break
        if m := resz_minta.match(elso):
            resz, tetel = m[1], None
            continue
        if (m := ROVATSZAM.match(elso)) and resz:
            cim = next((s.szoveg for s in vsor[1:] if s.felkover), vsor[1].szoveg if len(vsor) > 1 else "")
            rovatok.append(Rovat(resz, m[1], cim, []))
            tetel = None
            continue
        if (m := ROVATSZAM_CIMMEL.match(elso)) and resz and vsor[0].felkover:
            rovatok.append(Rovat(resz, m[1], m[2], []))
            tetel = None
            continue
        if (m := TETELSZAM.match(elso)) and rovatok:
            tetel = Tetel(f"{m[1]}/{m[2]}", [], {})
            rovatok[-1].tetelek.append(tetel)
            vsor = vsor[1:]
        elif (m := TETELSZAM_TARTALOMMAL.match(elso)) and rovatok:
            tetel = Tetel(f"{m[1]}/{m[2]}", [], {})
            rovatok[-1].tetelek.append(tetel)
            vsor = [_szetvalaszt(vsor[0], elso[:len(elso) - len(m[3])])] + vsor[1:]
        if not rovatok:
            elotte.extend(vsor)
            continue
        if tetel is None:  # tételszám nélküli rovat (pl. „1. Általános adatok”)
            tetel = Tetel(f"{rovatok[-1].szam}/–", [], {})
            rovatok[-1].tetelek.append(tetel)
        for s in _osszevon(vsor):
            if (meta := _meta_bontas(s.szoveg)) is not None:
                tetel.meta |= meta
            else:
                tetel.sorok.append(s)
    return rovatok, elotte


def cimkes_ertek(sor: Sor, cimke: str) -> Mezo | None:
    """„Címke: érték” sorból az érték, ha a sor ezzel a címkével kezdődik (a záró pont nélkül)."""
    szoveg = sor.szoveg
    if not kulcs(szoveg.split(":", 1)[0]) == kulcs(cimke) or ":" not in szoveg:
        return None
    ertek = szoveg.split(":", 1)[1].strip()
    return Mezo(ertek, sor.oldal, sor.teglalap) if ertek else None


def helyek_finomitasa(pdf: str | Path, mezok) -> None:
    """A mezők téglalapját a tényleges értékre szűkíti (a címke nélkül).

    A mező eredetileg a teljes sort jelöli; itt a PDF-ben megkeressük az értéket
    a sor területén belül. Ha nem található (pl. sortörés miatt), a sor marad.
    """
    with pymupdf.open(pdf) as doc:
        for m in mezok:
            if m is None or not m.ertek:
                continue
            oldal = doc[m.oldal - 1]
            terulet = pymupdf.Rect(m.teglalap) + (-1, -1, 1, 1)
            talalat = oldal.search_for(m.ertek, clip=terulet)
            if talalat:
                m.teglalap = egyesit([tuple(r) for r in talalat])
