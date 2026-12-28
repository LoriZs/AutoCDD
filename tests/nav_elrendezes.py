"""Szintetikus TTNY-PDF a valódi NAV-elrendezés szerint – csak kitalált adatokkal.

Az elrendezés (koordináták, betűméretek, nem félkövér címkék, többsoros
címkék és értékek, szóközös dátumok, a NAV-fejléc és a pecsétidő) öt valódi
lekérdezés maszkolt szerkezetleírásából származik. Két
rácsváltozat létezik: „A” (név / rövid név / nemzeti szám; adószám /
cégjegyzékszám / cím) és „B” (név / nemzeti szám / adószám; cégjegyzékszám / cím,
rövid név nélkül).
"""
from __future__ import annotations

from pathlib import Path

import pymupdf

BETU = Path("C:/Windows/Fonts/arial.ttf")
BETU_FELKOVER = Path("C:/Windows/Fonts/arialbd.ttf")
SORKOZ = 9.2

JELLEG_A = ["Szavazati jog vagy tulajdoni hányad legalább", "huszonöt százalékával rendelkezik - Pmt. 3.§ 38.",
            "pont a)"]
JELLEG_F = ["A szervezet vezető tisztségviselője, bizalmi", "vagyonkezelési jogviszony esetén a vagyonrendelő,",
            "vagyonkezelő, kedvezményezett vagy a", "vagyonkezelést ellenőrző nem természetes",
            "személy vezető tisztségviselője - Pmt. 3.§ 38. pont", "f)"]

# Kitalált adatok (valós személyhez vagy céghez nem kapcsolódnak)
ADAT_A = dict(
    felhasznalo="Teszt Elek", azonosito="9912345", idopont="2024. 11. 04. 11:25:31", ugyiratszam="417",
    nev=["FENYŐLIGET-MINTA SZOLGÁLTATÓ KERESKEDELMI,", "TANÁCSADÓ ÉS SZOLGÁLTATÓ KFT."],
    rovid_nev=["FENYŐLIGET-MINTA SZOLGÁLTATÓ KFT."], nemzeti="HU0109990099", adoszam="99000093-2-43",
    cegjegyzekszam="0109990099", cim=["HU- 1111 Budapest, Mintakert u. 9. 3/12"],
    rogzites="2024. 05. 06.", beerkezes="2024. 05. 06. 08:41:12", nyomtatvany="TTNY",
    tulajdonosok=[
        dict(viselt_nev="Minta Péter Pál", szuletesi_nev="Minta Péter Pál", hely="Budapest", ido="1980. 04. 12.",
             allam="magyar", kod="HUN", jelleg=JELLEG_A, betu="a", mertek="60.5",
             cim=["HU- 1112 Budapest, Próba utca", "5. 2/7"]),
        dict(viselt_nev="Teszt Anna", szuletesi_nev="Próba Anna", hely="Szeged", ido="1978. 02. 14.",
             allam="magyar", kod="HUN", jelleg=JELLEG_F, betu="f", mertek="0",
             cim=["HU- 6720 Szeged, Minta tér 1."]),
    ],
)
ADAT_B = dict(
    felhasznalo="Teszt Elek", azonosito="9954321", idopont="2025. 03. 22. 04:43:44", ugyiratszam="88",
    nev=["TÖLGYMINTA KERESKEDELMI SZOLGÁLTATÓ ÉS ZRT"], rovid_nev=None, nemzeti="HU1309990044",
    adoszam="99000048-2-13", cegjegyzekszam="13-09-990044", cim=["HU- 2600 Vác, Minta köz 4"],
    rogzites="2025. 03. 10.", beerkezes="2025. 03. 10. 09:14:22", nyomtatvany="TTNY",
    tulajdonosok=[
        dict(viselt_nev="Kovács Minta", szuletesi_nev="Kovács Minta", hely="Vác", ido="1961. 01. 19.",
             allam="szlovák", kod="SVK", jelleg=JELLEG_F, betu="f", mertek="0",
             cim=["SK- 81101 Bratislava, Vzorová 2"]),
    ],
)


def _racs(oldal, x, y, cellak, betu):
    """Egy rácssor: cellánként (címkesorok, értéksorok); visszaadja a következő sor tetejét."""
    max_cimke = max(len(c) for c, _ in cellak)
    max_ertek = max(len(e) for _, e in cellak)
    ertek_y = y + SORKOZ * (max_cimke - 1) + 13.7
    for (cimke, ertek), xx in zip(cellak, x):
        for i, sor in enumerate(cimke):
            oldal.insert_text((xx, y + i * SORKOZ + 6), sor, fontsize=6.8, fontname=betu)
        for i, sor in enumerate(ertek):
            oldal.insert_text((xx, ertek_y + i * SORKOZ + 6), sor, fontsize=6.8, fontname=betu)
    return ertek_y + SORKOZ * max_ertek + 12


def _adatszolgaltato_racs(oldal, x, y, a, valtozat, betu):
    if valtozat == "A":
        y = _racs(oldal, x, y, [(["Adatszolgáltató neve"], a["nev"]),
                                (["Adatszolgáltató rövid neve"], a["rovid_nev"]),
                                (["Adatszolgáltató nemzeti nyilvántartási száma"], [a["nemzeti"]])], betu)
        return _racs(oldal, x, y, [(["Adatszolgáltató adószáma / adóazonosítója"], [a["adoszam"]]),
                                   (["Adatszolgáltató cégjegyzékszáma / nyilvántartási", "száma"],
                                    [a["cegjegyzekszam"]]),
                                   (["Adatszolgáltató címe"], a["cim"])], betu)
    y = _racs(oldal, x, y, [(["Adatszolgáltató neve"], a["nev"]),
                            (["Adatszolgáltató nemzeti nyilvántartási száma"], [a["nemzeti"]]),
                            (["Adatszolgáltató adószáma / adóazonosítója"], [a["adoszam"]])], betu)
    return _racs(oldal, x[:2], y, [(["Adatszolgáltató cégjegyzékszáma / nyilvántartási", "száma"],
                                    [a["cegjegyzekszam"]]),
                                   (["Adatszolgáltató címe"], a["cim"])], betu)


def nav_ttny_pdf(ut: Path, valtozat: str = "A") -> dict:
    """Elkészíti a PDF-et; visszaadja a felhasznált (kitalált) adatokat."""
    a = ADAT_A if valtozat == "A" else ADAT_B
    doc = pymupdf.open()
    oldal = doc.new_page(width=612, height=792)
    oldal.insert_font(fontname="F0", fontfile=str(BETU))
    oldal.insert_font(fontname="F1", fontfile=str(BETU_FELKOVER))
    for y, s in [(44.2, f"Bejelentkezett felhasználó: {a['felhasznalo']}"), (56.3, "Jogosultság / Szerepkör: Szolgáltatói"),
                 (79.7, f"Bekérdezés azonosító: {a['azonosito']}"), (91.9, f"Bekérdezés időpontja: {a['idopont']}")]:
        oldal.insert_text((36, y + 6.5), s, fontsize=7.5, fontname="F0")
    oldal.insert_text((421.3, 51.3 + 8.5), "Nemzeti Adó- és Vámhivatal", fontsize=10, fontname="F1")
    oldal.insert_text((455.8, 82.4 + 7), a["idopont"].replace(" ", "")[:11] + " " + a["idopont"][-8:-3],
                      fontsize=8, fontname="F0")
    oldal.insert_text((148.8, 122.6 + 9.5), "Tényleges tulajdonosi nyilvántartáshoz kapcsolódó lekérdezés",
                      fontsize=11.2, fontname="F0")
    oldal.insert_text((38.2, 158.8 + 6), "Az adathozzáféréshez szükséges ügyiratszám:", fontsize=6.8, fontname="F0")
    oldal.insert_text((324.9, 158.8 + 6), a["ugyiratszam"], fontsize=6.8, fontname="F0")
    oldal.insert_text((38.2, 170.3 + 6), "Az adathozzáférésre egyedi vezetői utasítás alapján kerül sor:",
                      fontsize=6.8, fontname="F0")
    oldal.insert_text((324.9, 170.3 + 6), "Nem", fontsize=6.8, fontname="F0")

    y = _adatszolgaltato_racs(oldal, [48.0, 221.5, 395.0], 212.5, a, valtozat, "F0")
    oldal.insert_text((48.8, y + 8 + 7.5), "Részletes adatok", fontsize=9, fontname="F0")
    oldal.insert_text((48.8, y + 43 + 7), "BEJELENTETT ADATOK", fontsize=8.2, fontname="F0")
    x2 = [49.5, 222.0, 394.5]
    y = _racs(oldal, x2, y + 74, [(["Rögzítés dátuma"], [a["rogzites"]]), (["Beérkezés időpontja"], [a["beerkezes"]]),
                                  (["Bejelentő nyomtatvány"], [a["nyomtatvany"]])], "F0")
    y = _adatszolgaltato_racs(oldal, x2, y, a, valtozat, "F0")
    def uj_oldal():
        o = doc.new_page(width=612, height=792)
        o.insert_font(fontname="F0", fontfile=str(BETU))
        return o

    for t in a["tulajdonosok"]:
        if y > 560:  # a tulajdonosi blokk nem fér ki: új oldalon kezdődik
            oldal, y = uj_oldal(), 38.0
        oldal.insert_text((48.8, y + 6), "Tényleges tulajdonos / tényleges tulajdonosok", fontsize=6.8, fontname="F0")
        x3 = [73.5, 236.5, 399.5]
        y = _racs(oldal, x3, y + 21.2, [(["Viselt név"], [t["viselt_nev"]]), (["Születési név"], [t["szuletesi_nev"]]),
                                        (["Születési hely"], [t["hely"]])], "F0")
        y = _racs(oldal, x3, y, [(["Születési idő"], [t["ido"]]), (["Állampolgárság"], [t["allam"]]),
                                 (["Állampolgárság kód"], [t["kod"]])], "F0")
        y = _racs(oldal, x3, y, [(["Érdekeltség jellege"], t["jelleg"]), (["Érdekeltség mértéke"], [t["mertek"]]),
                                 (["Cím"], t["cim"])], "F0")
    if y > 700:
        oldal, y = uj_oldal(), 38.0
    oldal.insert_text((47.2, y + 30 + 7), "TÁJÉKOZTATÁS", fontsize=8.2, fontname="F0")
    oldal.insert_text((45, y + 58 + 6), "Az adatbázisban szereplő adatok a számlavezetők adatszolgáltatásából "
                      "származnak.", fontsize=6.8, fontname="F0")
    for i in range(doc.page_count):  # az oldalszámok a végén (a korábbi oldalobjektumok ekkor már nem érvényesek)
        o = doc[i]
        o.insert_font(fontname="F0", fontfile=str(BETU))
        o.insert_text((292.4, 769.2 + 6), f"Oldal: {i + 1}/{doc.page_count}", fontsize=6.8, fontname="F0")
    doc.save(ut)
    return a


def elvart(a: dict) -> dict[str, str]:
    """Az elvárt mezőértékek (a ``TtnyLekerdezes.mezok()`` kulcsaival); a jellegnél a betűjel."""
    e = {"felhasznalo": a["felhasznalo"], "szerepkor": "Szolgáltatói", "azonosito": a["azonosito"],
         "idopont": a["idopont"], "ugyiratszam": a["ugyiratszam"], "vezetoi_utasitas": "Nem",
         "adatszolgaltato.nev": " ".join(a["nev"]), "adatszolgaltato.nemzeti_nyilvantartasi_szam": a["nemzeti"],
         "adatszolgaltato.adoszam": a["adoszam"], "adatszolgaltato.cegjegyzekszam": a["cegjegyzekszam"],
         "adatszolgaltato.cim": " ".join(a["cim"]), "rogzites_datuma": a["rogzites"],
         "beerkezes_idopontja": a["beerkezes"], "nyomtatvany": a["nyomtatvany"]}
    if a["rovid_nev"]:
        e["adatszolgaltato.rovid_nev"] = " ".join(a["rovid_nev"])
    for i, t in enumerate(a["tulajdonosok"], start=1):
        p = f"tulajdonos[{i}]."
        e |= {p + "viselt_nev": t["viselt_nev"], p + "szuletesi_nev": t["szuletesi_nev"],
              p + "szuletesi_hely": t["hely"], p + "szuletesi_ido": t["ido"], p + "allampolgarsag": t["allam"],
              p + "allampolgarsag_kod": t["kod"], p + "erdekeltseg_jellege": t["betu"],
              p + "erdekeltseg_merteke": t["mertek"], p + "cim": " ".join(t["cim"])}
    return e
