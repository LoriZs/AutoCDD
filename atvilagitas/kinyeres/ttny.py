"""A NAV TTNY-lekérdezés (Tényleges tulajdonosi nyilvántartáshoz kapcsolódó lekérdezés) PDF-jének beolvasása.

Használat::

    from atvilagitas.kinyeres.ttny import kinyer_ttny
    adat = kinyer_ttny("MINTA_TTNY_U-0001_Kekfeny.pdf")
    adat.tulajdonosok[0].viselt_nev.ertek

Ha a valódi NAV-PDF-ben egy címke másképp szerepel, elég az alábbi
címkelistákat módosítani.
"""
from __future__ import annotations

from pathlib import Path

from .modellek import Adatszolgaltato, Mezo, TenylegesTulajdonos, TtnyLekerdezes
from .pdf_alap import (cimke_ertek_parok, cimke_reszek, helyek_finomitasa, kulcs, normal_cellak, soros_mezok,
                       sorok_beolvasasa)

# A teljes sorra illeszkedő zajszövegek: lábléc, oldalszám, a NAV fejléce és pecsétideje, a minta pecséthelye.
ZAJ = [
    r"^Oldal: \d+\s*/\s*\d+$",
    r"^Nemzeti Adó- és Vámhivatal$",
    r"^\d{4}\.\s?\d{2}\.\s?\d{2}\.?\s+\d{2}:\d{2}$",
    r"^MINTA – kitalált adatok",
    r"^MINTA – nem hatósági$",
    r"^dokumentum$",
    r"^\(a NAV hitelesítő pecsétjének helye\)$",
]

# „Címke: érték” mezők (a fejlécben és a cím alatt)
SOROS_CIMKEK = {
    "bejelentkezett felhasználó": "felhasznalo",
    "jogosultság / szerepkör": "szerepkor",
    "bekérdezés azonosító": "azonosito",
    "bekérdezés időpontja": "idopont",
    "az adathozzáféréshez szükséges ügyiratszám": "ugyiratszam",
    "az adathozzáférésre egyedi vezetői utasítás alapján kerül sor": "vezetoi_utasitas",
}

ADATSZOLGALTATO_CIMKEK = {
    "adatszolgáltató neve": "nev",
    "adatszolgáltató rövid neve": "rovid_nev",
    "adatszolgáltató nemzeti nyilvántartási száma": "nemzeti_nyilvantartasi_szam",
    "adatszolgáltató adószáma / adóazonosítója": "adoszam",
    "adatszolgáltató cégjegyzékszáma / nyilvántartási száma": "cegjegyzekszam",
    "adatszolgáltató címe": "cim",
}

BEJELENTES_CIMKEK = {
    "rögzítés dátuma": "rogzites_datuma",
    "beérkezés időpontja": "beerkezes_idopontja",
    "bejelentő nyomtatvány": "nyomtatvany",
}

TULAJDONOS_CIMKEK = {
    "viselt név": "viselt_nev",
    "születési név": "szuletesi_nev",
    "születési hely": "szuletesi_hely",
    "születési idő": "szuletesi_ido",
    "állampolgárság": "allampolgarsag",
    "állampolgárság kód": "allampolgarsag_kod",
    "érdekeltség jellege": "erdekeltseg_jellege",
    "érdekeltség mértéke": "erdekeltseg_merteke",
    "cím": "cim",
}

TULAJDONOS_BLOKK = "tényleges tulajdonos / tényleges tulajdonosok"
ZARO_SZAKASZ = "tájékoztatás"
SZAKASZCIMEK = ["részletes adatok", "bejelentett adatok"]

# A rácsban a címkéket a szövegük alapján ismerjük fel: a valódi NAV-PDF-ben a
# címkék nem félkövérek (öt valódi lekérdezés maszkolt szerkezete alapján).
RACS_CIMKEK = [*ADATSZOLGALTATO_CIMKEK, *BEJELENTES_CIMKEK, *TULAJDONOS_CIMKEK,
               TULAJDONOS_BLOKK, ZARO_SZAKASZ, *SZAKASZCIMEK]
RACS_CIMKERESZEK = cimke_reszek(RACS_CIMKEK)


def _cimke_e(sor) -> bool:
    """Címke(rész)-e a sor: ismert címkeszöveg vagy annak eleje/vége, illetve félkövér szöveg."""
    return kulcs(sor.szoveg) in RACS_CIMKERESZEK or sor.felkover

# A kötelezőnek tekintett alapmezők (ha hiányoznak, figyelmeztetés készül)
KOTELEZO = ["azonosito", "idopont", "ugyiratszam"]


def kinyer_ttny(pdf: str | Path) -> TtnyLekerdezes:
    pdf = Path(pdf)
    eredmeny = TtnyLekerdezes(fajl=pdf.name)
    sorok = sorok_beolvasasa(pdf, ZAJ)

    # 1. „Címke: érték” mezők
    soros, felhasznalt = soros_mezok(sorok, SOROS_CIMKEK)
    for nev, mezo in soros.items():
        setattr(eredmeny, nev, mezo)

    # 2. A rács: címke–érték párok dokumentumsorrendben, szakaszok szerint
    parok = cimke_ertek_parok(normal_cellak(sorok, felhasznalt, _cimke_e))
    adatszolgaltatok: list[dict[str, Mezo]] = [{}]
    tulajdonos: TenylegesTulajdonos | None = None
    ismeretlen: list[str] = []

    for cimke_cella, ertek_cella in parok:
        k = kulcs(cimke_cella.szoveg)
        if k == ZARO_SZAKASZ:
            break
        if k in SZAKASZCIMEK:
            continue
        if k == TULAJDONOS_BLOKK:
            tulajdonos = TenylegesTulajdonos()
            eredmeny.tulajdonosok.append(tulajdonos)
            continue
        ertek = ertek_cella.mezo() if ertek_cella else None

        if tulajdonos is not None and k in TULAJDONOS_CIMKEK:
            setattr(tulajdonos, TULAJDONOS_CIMKEK[k], ertek)
        elif k in BEJELENTES_CIMKEK:
            setattr(eredmeny, BEJELENTES_CIMKEK[k], ertek)
        elif k in ADATSZOLGALTATO_CIMKEK:
            nev = ADATSZOLGALTATO_CIMKEK[k]
            if nev in adatszolgaltatok[-1]:  # ugyanaz a címke újra: második előfordulás
                adatszolgaltatok.append({})
            adatszolgaltatok[-1][nev] = ertek
        else:
            ismeretlen.append(cimke_cella.szoveg)

    # 3. Az adatszolgáltató adatai: az első előfordulás, az esetleges ismétléssel összevetve
    eredmeny.adatszolgaltato = Adatszolgaltato(**adatszolgaltatok[0])
    for masodik in adatszolgaltatok[1:]:
        for nev, mezo in masodik.items():
            elso = adatszolgaltatok[0].get(nev)
            if (elso.ertek if elso else None) != (mezo.ertek if mezo else None):
                eredmeny.figyelmeztetesek.append(
                    f"Az adatszolgáltató „{nev}” mezője kétféle értékkel szerepel: "
                    f"„{elso.ertek if elso else '–'}” és „{mezo.ertek if mezo else '–'}”."
                )

    # 4. Ellenőrzések
    for nev in KOTELEZO:
        if getattr(eredmeny, nev) is None:
            eredmeny.figyelmeztetesek.append(f"Nem található a(z) „{nev}” mező.")
    if not eredmeny.tulajdonosok:
        eredmeny.figyelmeztetesek.append("A lekérdezésben nem található tényleges tulajdonos.")
    for i, t in enumerate(eredmeny.tulajdonosok, start=1):
        hianyzo = [n for n, m in vars(t).items() if m is None]
        if hianyzo:
            eredmeny.figyelmeztetesek.append(f"A(z) {i}. tényleges tulajdonosnál hiányzik: {', '.join(hianyzo)}.")
        if t.erdekeltseg_jellege and t.jelleg_betujel is None:
            eredmeny.figyelmeztetesek.append(f"A(z) {i}. tényleges tulajdonos érdekeltségének jellege nem ismerhető fel.")
    if ismeretlen:
        eredmeny.figyelmeztetesek.append("Ismeretlen címkék (nem dolgoztuk fel): " + "; ".join(ismeretlen))
    helyek_finomitasa(pdf, eredmeny.mezok().values())
    return eredmeny
