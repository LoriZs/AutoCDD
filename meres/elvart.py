"""Az elvárt (helyes) értékek a szintetikus minta-PDF-ekhez.

Forrás: ``tesztadatok/mintaadatok_data.py`` – ugyanaz az adat, amelyből a
minta-PDF-ek készültek. Két értéket a PDF-generátor rögzítetten ír ki
(szerepkör: „Szolgáltatói”, vezetői utasítás: „Nem”); ezeket itt is így vesszük.
"""
from __future__ import annotations

import importlib.util
from functools import cache
from pathlib import Path

GYOKER = Path(__file__).resolve().parent.parent
MINTAADAT = GYOKER / "tesztadatok" / "mintaadatok_data.py"
PDF_MAPPA = GYOKER / "tesztadatok" / "pdf"


@cache
def mintaadat():
    spec = importlib.util.spec_from_file_location("mintaadatok_data", MINTAADAT)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def ttny_pdf(ugyfel: str) -> Path:
    """„Ü-0001” → a megfelelő minta-TTNY-PDF útvonala."""
    talalat = sorted(PDF_MAPPA.glob(f"MINTA_TTNY_{ugyfel.replace('Ü', 'U')}_*.pdf"))
    if not talalat:
        raise FileNotFoundError(f"Nincs minta-TTNY ehhez: {ugyfel}")
    return talalat[0]


def ttny_ugyfelek() -> list[str]:
    return sorted(mintaadat().TTNY)


def elvart_ttny(ugyfel: str) -> dict[str, str]:
    """Az elvárt mezőértékek a ``TtnyLekerdezes.mezok()`` kulcsaival.

    Az érdekeltség jellegénél az elvárt érték a Pmt. 3. § 38. pontjának
    alpontja (pl. „a”), mert a mintaadat ezt tárolja.
    """
    d = mintaadat()
    c, t = d.CEGEK[ugyfel], d.TTNY[ugyfel]
    e = {
        "felhasznalo": d.LEKERDEZO["felhasznalo"],
        "szerepkor": "Szolgáltatói",
        "azonosito": t["azon"],
        "idopont": t["ido"],
        "ugyiratszam": t["ugyirat"],
        "vezetoi_utasitas": "Nem",
        "adatszolgaltato.nev": c["nev"],
        "adatszolgaltato.rovid_nev": c["rovid"],
        "adatszolgaltato.nemzeti_nyilvantartasi_szam": c["cgj"],
        "adatszolgaltato.adoszam": c["adoszam"],
        "adatszolgaltato.cegjegyzekszam": c["cgj"],
        "adatszolgaltato.cim": c["szekhely"],
        "rogzites_datuma": t["rogz"],
        "beerkezes_idopontja": t["beerk"],
        "nyomtatvany": t["nyomtatvany"],
    }
    for i, o in enumerate(t["to"], start=1):
        p = f"tulajdonos[{i}]."
        e |= {
            p + "viselt_nev": o["nev"],
            p + "szuletesi_nev": o["szulnev"],
            p + "szuletesi_hely": o["hely"],
            p + "szuletesi_ido": o["ido"],
            p + "allampolgarsag": o["allam"],
            p + "allampolgarsag_kod": o["kod"],
            p + "erdekeltseg_jellege": o["jelleg"],
            p + "erdekeltseg_merteke": o["mertek"],
            p + "cim": o["cim"],
        }
    return e


def cegkivonat_pdf(ceg: str) -> Path:
    """„Ü-0001” vagy „H-0002” → a megfelelő minta-cégkivonat útvonala."""
    talalat = sorted(PDF_MAPPA.glob(f"MINTA_cegkivonat_{ceg.replace('Ü', 'U')}_*.pdf"))
    if not talalat:
        raise FileNotFoundError(f"Nincs minta-cégkivonat ehhez: {ceg}")
    return talalat[0]


def cegkivonat_cegek() -> list[str]:
    return sorted(mintaadat().CEGEK)


def elvart_cegkivonat(ceg: str) -> dict[str, str]:
    """Az elvárt mezőértékek a ``Cegkivonat.mezok()`` kulcsaival.

    A PDF-generátor néhány értéket rögzítetten vagy származtatva ír ki; ezeket
    itt ugyanúgy képezzük: adószám-státusz („érvényes adószám”), pénznem („Ft”),
    EUID („HUOCCSZ.” + cégjegyzékszám), a létesítő okirat kelte (a bejegyzés
    dátuma „2018. 06. 11.” alakban).
    """
    from atvilagitas.kinyeres.modellek import MAGYAR_HONAPOK

    c = mintaadat().CEGEK[ceg]
    h, ks = c["hatalyos"], c["keszult"]
    e = {
        "hatalyos_datum": f"{h.year}. {MAGYAR_HONAPOK[h.month - 1]} {h.day}.",
        "keszult": f"{ks:%Y/%m/%d %H:%M:%S}",
        "cegjegyzekszam": c["cgj"],
        "cegforma": c["forma"],
        "bejegyzes_datuma": c["bejegyezve"],
        "nev": c["nev"],
        "rovid_nev": c["rovid"],
        "szekhely": c["szekhely"],
        "letesito_okirat_kelte": c["bejegyezve"].replace("/", ". ") + ".",
        "jegyzett_toke": f"{c['toke']:,}".replace(",", " "),
        "toke_penznem": "Ft",
        "statisztikai_szamjel": c["statszam"],
        "adoszam": c["adoszam"],
        "kozossegi_adoszam": c["kozossegi"],
        "adoszam_statusza": "érvényes adószám",
        "kezbesitesi_cim": c["email"],
        "email": c["email"],
        "cegbirosag": c["birosag"],
        "euid": "HUOCCSZ." + c["cgj"],
    }
    for i, (kod, megn, fo) in enumerate(c["tevekenyseg"], start=1):
        e |= {f"tevekenyseg[{i}].teaor": kod, f"tevekenyseg[{i}].megnevezes": megn}
        if fo:
            e[f"tevekenyseg[{i}].fotevekenyseg"] = "Főtevékenység."
    for i, v in enumerate(c["vezetok"], start=1):
        p = f"vezeto[{i}]."
        e |= {p + "nev": v["nev"], p + "anyja_neve": v["an"], p + "szuletesi_ido": v["szul"],
              p + "lakcim": v["cim"], p + "adoazonosito_jel": v["adoaz"], p + "kepviselet_modja": v["mod"],
              p + "tisztseg": v["tisztseg"], p + "jogviszony_kezdete": v["kezdet"]}
    for i, (szam, nyit, kezeli, _) in enumerate(c["bank"], start=1):
        p = f"bankszamla[{i}]."
        e |= {p + "szamlaszam": szam, p + "nyitas_datuma": nyit, p + "kezelo": kezeli}
    for i, t in enumerate(c["tagok"], start=1):
        p = f"tag[{i}]."
        if "ceg" in t:
            e |= {p + "nev": t["ceg"], p + "cim": t["cim"], p + "cegjegyzekszam": t["cgj"], p + "euid": t["euid"]}
        else:
            e |= {p + "nev": t["nev"], p + "anyja_neve": t["an"], p + "szuletesi_ido": t["szul"], p + "cim": t["cim"]}
        if t.get("szavazat"):
            e[p + "szavazati_tobbseg"] = "A szavazati jog mértéke meghaladja az 50%-ot."
        e[p + "tagsag_kezdete"] = t["kezdet"]
    return e
