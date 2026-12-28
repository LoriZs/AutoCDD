"""A kinyert adatok átvétele a nyilvántartásba (Ügyfelek és Személyek lap).

Tervezési döntések:

* a cégkivonat és a TTNY automatikus összevetése elmarad (a cégkivonat nem mutatja a
  tulajdoni arányokat, így a tényleges tulajdonos belőle nem vezethető le);
* a tényleges tulajdonosokat a program **a TTNY-ből** veszi át: a Személyek lapra
  (adatforrás: „TTNY”; Pmt. 9. § (5)–(6), a körülményt a megjegyzés rögzíti) és az
  Ügyfelek lap „Tényleges tulajdonos(ok) a TTNY szerint” oszlopába „Név (arány%); …” alakban;
* a vezető tisztségviselők a cégkivonatból kerülnek a Személyek lapra;
* az eltérésjelzés oszlopait (adatlap szerinti tulajdonos, eltérés, dátum, határidő,
  beküldés) az Admin tölti a ⑧/b lépésben – a program ide nem ír;
* az „Átvilágítás kezdete” a jóváhagyáskor kerül be, az indítás napjával; az „Átvilágítást
  jóváhagyta” és a „Jóváhagyás ideje” az ellenőrző nézet (③/b) jóváhagyását rögzíti;
* a kinyert érték minden kézi javítása külön Változásnapló-bejegyzést kap (a kinyerés
  pontossága így élesben is mérhető, valós adat továbbadása nélkül).
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from ..kinyeres.modellek import Cegkivonat, TtnyLekerdezes
from .excel import Nyilvantartas
from .. import naptar

CEGFORMA_ROVIDITES = {
    "korlátolt felelősségű társaság": "Kft.",
    "zártkörűen működő részvénytársaság": "Zrt.",
    "nyilvánosan működő részvénytársaság": "Nyrt.",
    "betéti társaság": "Bt.",
    "közkereseti társaság": "Kkt.",
    "egyéni cég": "e.c.",
}
TTNY_MEGJEGYZES = "TTNY-ből rögzítve (Pmt. 9. § (5)–(6)); bekérdezés-azonosító: {azon}"
JAVITAS_LAP = "Ellenőrző nézet"
JAVITAS_FORRAS = "Admin javította ({forras})"
FORRAS_SORREND = ["cégkivonat", "TTNY"]


@dataclass
class AtvetelEredmeny:
    ugyfel: str
    uj_ugyfel: bool
    uj_szemelyek: list[str] = field(default_factory=list)
    modositott_mezok: int = 0
    javitasok: int = 0
    mentes: Path | None = None


# ---------------------------------------------------------------------- leképezés (tiszta függvények)
def ugyfel_adatok_cegkivonatbol(ck: Cegkivonat, beolvasva: date) -> dict[str, object]:
    """Az Ügyfelek lap cégkivonat-oszlopai (fejléc → érték); a ki nem nyert mezők kimaradnak."""
    fo = ck.fotevekenyseg
    adatok = {
        "Név / cégnév": _e(ck.nev),
        "Rövidített név": _e(ck.rovid_nev),
        "Cégforma": cegforma_rovid(_e(ck.cegforma)),
        "Cégjegyzékszám / nyilvántartási szám": _e(ck.cegjegyzekszam),
        "Adószám": _e(ck.adoszam),
        "Székhely": _e(ck.szekhely),
        "Telephely(ek)": "; ".join(t.cim.ertek for t in ck.telephelyek if t.cim) or None,
        "Főtevékenység (TEÁOR)": f"{fo.teaor.ertek} {fo.megnevezes.ertek}" if fo and fo.teaor and fo.megnevezes else None,
        "Cégkivonat hatálya": _datum(ck.hatalyos_datum.datum()) if ck.hatalyos_datum else None,
        "Cégkivonat beolvasva": _datum(beolvasva),
    }
    return {k: v for k, v in adatok.items() if v is not None}


def ugyfel_adatok_ttnybol(t: TtnyLekerdezes) -> dict[str, object]:
    ido = t.idopont.idopont() if t.idopont else None
    adatok = {
        "TTNY-lekérdezés ideje": _datum(ido.date()) if ido else None,
        "TTNY bekérdezés-azonosító": _e(t.azonosito),
        "TTNY ügyiratszám": _e(t.ugyiratszam),
        "Tényleges tulajdonos(ok) a TTNY szerint (név, arány)": tulajdonosok_szovege(t),
    }
    return {k: v for k, v in adatok.items() if v is not None}


def tulajdonosok_szovege(t: TtnyLekerdezes) -> str | None:
    """„Név (arány%); Név (arány%)” – tizedesvesszővel."""
    reszek = []
    for tu in t.tulajdonosok:
        if not tu.viselt_nev:
            continue
        m = tu.mertek_szazalek
        reszek.append(tu.viselt_nev.ertek + (f" ({_szam_hu(m)}%)" if m is not None else ""))
    return "; ".join(reszek) or None


def szemelyek_ttnybol(t: TtnyLekerdezes) -> list[dict[str, object]]:
    ki = []
    for tu in t.tulajdonosok:
        if not tu.viselt_nev:
            continue
        ki.append({
            "Név": tu.viselt_nev.ertek,
            "Szerep": "tényleges tulajdonos",
            "Adatforrás": "TTNY",
            "Érdekeltség jellege (Pmt. 3. § 38.)": f"{tu.jelleg_betujel})" if tu.jelleg_betujel else None,
            "Érdekeltség mértéke (%)": _szam(tu.mertek_szazalek),
            "Állampolgárság": _e(tu.allampolgarsag),
            "Megjegyzés": TTNY_MEGJEGYZES.format(azon=_e(t.azonosito) or "–"),
        })
    return ki


def szemelyek_cegkivonatbol(ck: Cegkivonat) -> list[dict[str, object]]:
    """A vezető tisztségviselők (szerep: a tisztség zárójel előtti része, pl. „ügyvezető”)."""
    ki = []
    for v in ck.vezetok:
        if not v.nev:
            continue
        tisztseg = re.sub(r"\s*\(.*\)\s*$", "", v.tisztseg.ertek) if v.tisztseg else "vezető tisztségviselő"
        ki.append({"Név": v.nev.ertek, "Szerep": tisztseg, "Adatforrás": "cégkivonat"})
    return ki


def cegforma_rovid(cegforma: str | None) -> str | None:
    if cegforma is None:
        return None
    return CEGFORMA_ROVIDITES.get(cegforma.strip().lower(), cegforma)


# ---------------------------------------------------------------------- írás
def atvesz(xlsx: str | Path, ck: Cegkivonat | None, ttny: TtnyLekerdezes | None, felhasznalo: str,
           ugyfel: str | None = None, ma: date | None = None, kezdete: date | None = None,
           jovahagyas: datetime | None = None,
           javitasok: Iterable[tuple[str, str, str | None, str | None]] = ()) -> AtvetelEredmeny:
    """A cégkivonat és a TTNY adatainak beírása a nyilvántartásba, majd mentés.

    ``ugyfel``: az ügyfél azonosítója; ha nincs megadva, a program a cégjegyzékszám,
    majd az adószám alapján keresi, és ha nem találja, új ügyfelet vesz fel.
    ``kezdete``: az átvilágítás kezdete; ``jovahagyas``: az ellenőrző nézet jóváhagyásának
    időpontja (a jóváhagyó a ``felhasznalo``); ``javitasok``: (forrás, mező, kinyert, javított).
    """
    ma = ma or naptar.ma()
    with Nyilvantartas.megnyit(xlsx, felhasznalo) as ny:
        ugyfel = ugyfel or _ugyfel_keresese(ny, ck, ttny)
        uj = ugyfel is None or ny.ugyfel_sora(ugyfel) is None
        if ugyfel is None:
            ugyfel = ny.uj_ugyfel_azonosito()
        eredmeny = AtvetelEredmeny(ugyfel, uj)

        if ck is not None:
            adatok = ugyfel_adatok_cegkivonatbol(ck, ma)
            if uj:
                adatok = {"Ügyfél típusa": "jogi személy", **adatok}
            ny.ugyfel_beallit(ugyfel, adatok, forras="cégkivonat")
        elif uj:
            ny.ugyfel_beallit(ugyfel, {}, forras="TTNY")
        if ttny is not None:
            ny.ugyfel_beallit(ugyfel, ugyfel_adatok_ttnybol(ttny), forras="TTNY")

        szemelyek = (szemelyek_cegkivonatbol(ck) if ck else []) + (szemelyek_ttnybol(ttny) if ttny else [])
        for sz in szemelyek:
            uj_azon = _szemely_rogzitese(ny, ugyfel, sz)
            if uj_azon:
                eredmeny.uj_szemelyek.append(uj_azon)

        if kezdete is not None:
            ny.ugyfel_beallit(ugyfel, {"Átvilágítás kezdete": _datum(kezdete)}, forras="program")
        if jovahagyas is not None:
            ny.ugyfel_beallit(ugyfel, {"Átvilágítást jóváhagyta": felhasznalo,
                                       "Jóváhagyás ideje": jovahagyas.replace(second=0, microsecond=0)},
                              forras="ellenőrző nézet")
        eredmeny.modositott_mezok = len(ny.valtozasok)
        for forras, mezo, kinyert, javitott in javitasok:
            ny.naplo(ugyfel, JAVITAS_LAP, mezo, kinyert, javitott, JAVITAS_FORRAS.format(forras=forras))
            eredmeny.javitasok += 1
        eredmeny.mentes = ny.mentes(datetime.combine(ma, datetime.now().time()))
    return eredmeny


def _ugyfel_keresese(ny: Nyilvantartas, ck: Cegkivonat | None, ttny: TtnyLekerdezes | None) -> str | None:
    cgj = _e(ck.cegjegyzekszam) if ck else (_e(ttny.adatszolgaltato.cegjegyzekszam) if ttny else None)
    if cgj and (u := ny.ugyfel_keres("Cégjegyzékszám / nyilvántartási szám", cgj, _szamjegyek)):
        return u
    ado = _e(ck.adoszam) if ck else (_e(ttny.adatszolgaltato.adoszam) if ttny else None)
    if ado and (u := ny.ugyfel_keres("Adószám", ado, lambda x: _szamjegyek(x)[:8])):
        return u
    return None


def _szemely_rogzitese(ny: Nyilvantartas, ugyfel: str, sz: dict[str, object]) -> str | None:
    """Meglévő személy (azonos név) bővítése, vagy új személy a lista végére. Új esetén az azonosító."""
    forras = sz["Adatforrás"]
    for sor, meglevo in ny.szemelyek(ugyfel):
        if _nev_kulcs(meglevo.get("Név")) != _nev_kulcs(sz["Név"]):
            continue
        frissites: dict[str, object] = {}
        szerepek = [s.strip() for s in str(meglevo.get("Szerep") or "").split(";") if s.strip()]
        if not any(s.startswith(sz["Szerep"]) for s in szerepek):
            frissites["Szerep"] = "; ".join(szerepek + [sz["Szerep"]])
        forrasok = [f.strip() for f in str(meglevo.get("Adatforrás") or "").split(",") if f.strip()]
        if forras not in forrasok:
            forrasok.append(forras)
            frissites["Adatforrás"] = ", ".join(sorted(forrasok, key=lambda f: FORRAS_SORREND.index(f)
                                                       if f in FORRAS_SORREND else 99))
        for mezo in ("Érdekeltség jellege (Pmt. 3. § 38.)", "Érdekeltség mértéke (%)", "Állampolgárság"):
            if sz.get(mezo) is not None and (forras == "TTNY" or meglevo.get(mezo) in (None, "")):
                frissites[mezo] = sz[mezo]
        if sz.get("Megjegyzés"):
            regi = str(meglevo.get("Megjegyzés") or "")
            if "TTNY-ből rögzítve" not in regi:
                frissites["Megjegyzés"] = f"{regi}; {sz['Megjegyzés']}" if regi else sz["Megjegyzés"]
        ny.szemely_beallit(sor, ugyfel, frissites, forras)
        return None
    return ny.szemely_hozzaad(ugyfel, {k: v for k, v in sz.items() if v is not None}, forras)


# ---------------------------------------------------------------------- segédfüggvények
def _e(m) -> str | None:
    return m.ertek if m is not None and m.ertek else None


def _datum(d: date | None) -> datetime | None:
    """A munkafüzet a dátumokat éjféli időpontként tárolja."""
    return datetime(d.year, d.month, d.day) if d else None


def _szam(x: float | None):
    if x is None:
        return None
    return int(x) if float(x).is_integer() else x


def _szam_hu(x: float) -> str:
    return str(_szam(x)).replace(".", ",")


def _szamjegyek(s) -> str:
    return re.sub(r"\D", "", str(s))


def _nev_kulcs(s) -> str:
    s = re.sub(r"^(dr\.|ifj\.|id\.)\s*", "", str(s or "").strip(), flags=re.I)
    return re.sub(r"\s+", " ", s).casefold()
