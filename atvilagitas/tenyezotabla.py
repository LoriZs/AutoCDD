"""A kockázati tényezők táblázatának (``kockazati_tenyezok.xlsx``) előállítása – kezdő tartalom.

A tényezők nem a kódban élnek: a program a táblázatból építi fel az ellenőrzőlistát, így
szabályzatváltozáskor a felhasználó Excelben, programozás nélkül vezeti át a módosítást.
Ez a modul csak a **kezdő** táblázatot állítja elő; utána a táblázatot a cég szerkeszti.

Tartalom: minta, amelynek tényezői a NAV típusszabályzatában is szerepelnek (rövidített
megfogalmazásban). A bevezetéskor inaktív tételeket szabályzatfrissítéskor be lehet kapcsolni.
A cég a saját szabályzatának további tényezőit új sorként veszi fel.

A cég neve nem kerülhet a nyilvános repositoryba, ezért a forrásjelölés alapértéke
„cégszabályzat”; a cég saját példányát a ``szabalyzat/kockazati_tenyezok_keszitese.py``
script ``--forras`` kapcsolójával lehet előállítani (a ``szabalyzat/*.xlsx`` nincs a Gitben).
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

# ---------------------------------------------------------------------- a táblázat szerkezete
TENYEZOK_LAP, PARAMETEREK_LAP, SZABALYZAT_LAP, UTMUTATO_LAP = "Tényezők", "Paraméterek", "Szabályzat", "Útmutató"

AZONOSITO, SZOVEG, HATAS, MIKOR, FORRAS = "Azonosító", "Tényező", "Hatás", "Mikor vizsgálandó", "Forrás"
ETTOL, EDDIG, AKTIV, AUTOMATIKUS, MEGJEGYZES = ("Hatályos ettől", "Hatályos eddig", "Aktív", "Automatikus előjelölés",
                                                "Megjegyzés")
TENYEZO_FEJLECEK = [AZONOSITO, SZOVEG, HATAS, MIKOR, FORRAS, ETTOL, EDDIG, AKTIV, AUTOMATIKUS, MEGJEGYZES]

MAGAS, ALACSONY_FELTETEL = "magas", "alacsony-feltétel"
HATASOK = [MAGAS, ALACSONY_FELTETEL]
LETESITESKOR, FENNALLAS_ALATT, MINDKETTO = "létesítéskor", "fennállás alatt", "mindkettő"
MIKOROK = [LETESITESKOR, FENNALLAS_ALATT, MINDKETTO]
IGEN, NEM = "igen", "nem"

# Az „Automatikus előjelölés” értékei: ebből tudja a program, mely tényezőt jelölheti elő a nyilvántartás
# adataiból (így a kódnak nem kell azonosítót ismernie). A „figyelmeztetés” típusú csak jelez, nem jelöl.
AUTO_KOZSZEREPLO = "kiemelt közszereplő"
AUTO_HARMADIK_ORSZAG = "harmadik országbeli személy"
AUTO_SZANKCIO = "szankciós találat"
AUTO_NONPROFIT = "nonprofit szervezet (figyelmeztetés)"
AUTOMATIKUS_ERTEKEK = [AUTO_KOZSZEREPLO, AUTO_HARMADIK_ORSZAG, AUTO_SZANKCIO, AUTO_NONPROFIT]

# A Paraméterek lap: (megnevezés, érték, mértékegység, megjegyzés). A program a megnevezés alapján olvas.
P_FELULVIZSGALAT = "Felülvizsgálat gyakorisága"
P_ELORE_JELZES = "Jelzés a felülvizsgálat előtt"
PARAMETEREK = [
    ("Egyedi ügyleti megbízás összeghatára (természetes személy)", 300_000, "Ft",
     "Alacsony kategória alkalmazhatóságának összeghatára."),
    ("Rendszeres ügyleti megbízás összeghatára", 4_500_000, "Ft", "Adatrögzítési és alacsony kategória-határ."),
    ("Nonprofit szervezet éves bevételi határa", 5_000_000, "Ft", "NAV típusszabályzat (M-21)."),
    (P_FELULVIZSGALAT, 12, "hónap", "A legutóbbi besorolástól számítva. A nyilvántartás képlete jelenleg "
                                    "12 hónappal számol."),
    (P_ELORE_JELZES, 30, "nap", "Ennyi nappal az esedékesség előtt jelez a program."),
]

# A Szabályzat lap kulcsai
SZ_NEV, SZ_VALTOZAT, SZ_HATALY = "Szabályzat neve", "Változat", "Hatálybalépés napja"

NAV = "NAV típusszabályzat"
_SZABALYZAT = "{forras}"  # a cég szabályzata; a forrásjelölés kapcsolóval állítható

# (azonosító, szöveg, hatás, mikor, forráshely, aktív, automatikus, megjegyzés)
TENYEZOK = [
    # --- az alacsony kategória feltételei ---------------------------------------
    ("A-01", "Az ügyfél közigazgatási hatóság.", ALACSONY_FELTETEL, MINDKETTO, f"{_SZABALYZAT}, alacsony kategória",
     True, "", ""),
    ("A-02", "Az ügyfél többségi állami tulajdonú gazdasági társaság.", ALACSONY_FELTETEL, MINDKETTO,
     f"{_SZABALYZAT}, alacsony kategória", True, "", ""),
    ("A-03", "Az ügyfél a Pmt. 1. § (1) bekezdés a)–e) pontja szerinti, az EU-ban székhellyel rendelkező szolgáltató, "
             "vagy a Pmt.-vel egyenértékű követelmények hatálya és felügyelet alatt álló harmadik országbeli szolgáltató.",
     ALACSONY_FELTETEL, MINDKETTO, f"{_SZABALYZAT}, alacsony kategória", True, "", ""),
    ("A-04", "Az ügyfél a Pmt. 5. §-a szerinti felügyeletet ellátó szerv.", ALACSONY_FELTETEL, MINDKETTO,
     f"{_SZABALYZAT}, alacsony kategória", True, "", ""),
    ("A-05", "Az ügyfél helyi önkormányzat, annak költségvetési szerve vagy központi államigazgatási szerv.",
     ALACSONY_FELTETEL, MINDKETTO, f"{_SZABALYZAT}, alacsony kategória", True, "", ""),
    ("A-06", "Az ügyfél az Európai Unió intézménye vagy szerve (pl. Európai Parlament, Európai Bizottság, "
             "Európai Központi Bank, Európai Beruházási Bank).", ALACSONY_FELTETEL, MINDKETTO,
     f"{_SZABALYZAT}, alacsony kategória", True, "", ""),
    ("A-07", "Az ügyfél tőzsdére bevezetett társaság, amelyre a tényleges tulajdonlás átláthatóságát biztosító "
             "közzétételi követelmények vonatkoznak.", ALACSONY_FELTETEL, MINDKETTO, f"{NAV}, alacsony kategória",
     False, "", ""),
    # --- magas tényezők -------------------------------------------------------------
    ("M-01", "A szabályzat tipológiai részében meghatározott szempont merül fel.", MAGAS,
     MINDKETTO, f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-02", "Összetett, bonyolult vagy az ügyfél tevékenysége alapján gazdaságilag, pénzügyileg nem megalapozott "
             "tulajdonosi struktúra.", MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória", True, "",
     "Holding vagy cég tulajdonos esetén érdemes megvizsgálni."),
    ("M-03", "Az ügyfél tényleges tulajdonosi adatai szerepelnek a NAV megbízhatatlan adatszolgáltatói "
             "adatbázisában.", MAGAS, MINDKETTO, f"{_SZABALYZAT}, magas kategória",
     True, "", ""),
    ("M-04", "Kétség merül fel az ügyfél vagy a tényleges tulajdonos adatainak, nyilatkozatainak valódiságával vagy "
             "megfelelőségével kapcsolatban.", MAGAS, MINDKETTO,
     f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-05", "A kötelezően rögzítendő adatokban, nyilatkozatokban vagy a másolandó okmányokban kétségre okot adó "
             "adat, tény merül fel.", MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-08", "Magas kockázatú földrajzi területen lévő lakóhely vagy székhely: magas korrupciós szintű ország; "
             "terrorizmust támogató vagy terrorszervezeteknek otthont adó ország; a pénzmosás és a terrorizmus "
             "finanszírozása elleni hatékony rendszerrel nem rendelkező ország; EU- vagy ENSZ BT-szankciók alatt "
             "álló ország.", MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-09", "Stratégiai hiányosságokkal rendelkező, kiemelt kockázatot jelentő harmadik országban bejegyzett "
             "szervezet vagy ilyen ország állampolgára az ügyfél döntéshozói vagy tulajdonosi szerkezetében "
             "(a fennállás alatt: a partnerei között is).", MAGAS, MINDKETTO,
     f"{_SZABALYZAT}, magas kategória", True, AUTO_HARMADIK_ORSZAG,
     "A program előjelöli, ha a nyilvántartásban nem EU/EGT-állampolgárságú személy szerepel; a kijelölt vezető "
     "ellenőrzi, hogy az ország szerepel-e az EU magas kockázatú harmadik országainak listáján."),
    ("M-10", "Harmadik országbeli állampolgár, aki tőketranszfer, ingatlan- vagy államkötvény-vásárlás, illetve "
             "társasági részesedésszerzés ellenében kér tartózkodási, letelepedési jogot vagy állampolgárságot.",
     MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-12", "Az ügyfél vagy tényleges tulajdonosa kiemelt közszereplő, kiemelt közszereplő közeli hozzátartozója "
             "vagy vele közeli kapcsolatban álló személy (kivéve a többségi állami vállalat vezető "
             "tisztségviselőjét).", MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória", True,
     AUTO_KOZSZEREPLO, "A magas besorolás a felülvizsgálatkor sem változik (NAV típusszabályzat, esetpélda); "
                       "a program felülvizsgálatkor is megmutatja."),
    ("M-13", "Az ügyfél vagy tényleges tulajdonosa bizalmi vagyonkezelő, kockázati- vagy magántőkealap.", MAGAS,
     LETESITESKOR, f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-14", "A hozzáférhető adatbázisokban az ügyféllel kapcsolatban olyan körülmény merül fel, amely miatt "
             "megerősített eljárás indokolt.", MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória",
     True, AUTO_SZANKCIO, "A program előjelöli, ha a nyilvántartásban szankciós találat szerepel."),
    ("M-15", "Az ügyfél, a rendelkezésre jogosult, a képviselő vagy a meghatalmazott nem jelent meg személyesen az "
             "azonosításhoz (Pmt. 17. § (1)).", MAGAS, LETESITESKOR, f"{_SZABALYZAT}, magas kategória",
     True, "", ""),
    ("M-17", "Minden egyéb eset, amelyet a szolgáltató bármely okból kockázatosnak minősít.", MAGAS, LETESITESKOR,
     f"{_SZABALYZAT}, magas kategória", True, "", ""),
    ("M-18", "Az ügyfél tulajdonosi körébe külföldön bejegyzett, nem ellenőrizhető tulajdonosi hátterű társaság vagy "
             "harmadik országbeli állampolgár kerül.", MAGAS, FENNALLAS_ALATT,
     f"{_SZABALYZAT}, magas kategória", True, AUTO_HARMADIK_ORSZAG, ""),
    # --- csak a NAV típusszabályzatban: inaktív, szabályzatfrissítéskor bekapcsolható ---------------------
    ("M-19", "Az ügyfél kezelt vagyon, vagy az ügyfél, illetve tényleges tulajdonosa zártkörű befektetési alap.",
     MAGAS, LETESITESKOR, f"{NAV}, magas kategória", False, "",
     "A NAV típusszabályzat az M-13-at két tényezőre bontja; bekapcsoláskor az M-13 szövegét érdemes egyeztetni."),
    ("M-20", "Magas kockázatú földrajzi terület: a proliferáció finanszírozása elleni hatékony rendszerrel nem "
             "rendelkező ország.", MAGAS, LETESITESKOR, f"{NAV}, magas kategória",
     False, "", "A NAV típusszabályzat az M-08 harmadik szempontját a proliferáció finanszírozásával egészíti ki."),
    ("M-21", "Az ügyfél olyan nonprofit szervezet, amely adományosztást végez, 5 millió Ft-nál magasabb éves "
             "bevétellel rendelkezik, nem közhasznú, illetve nem tartozik a 2021. évi XLIX. törvény hatálya alá.",
     MAGAS, FENNALLAS_ALATT, f"{NAV}, magas kategória", False, AUTO_NONPROFIT, ""),
    ("M-22", "Az ügyfél konfliktuszónában (vagy annak közelében) működő, illetve ilyen szervezettel kapcsolatban álló "
             "nonprofit szervezet.", MAGAS, FENNALLAS_ALATT, f"{NAV}, magas kategória", False, "",
     ""),
]

UTMUTATO = [
    "A kockázati tényezők táblázata – útmutató",
    "",
    "A program ebből a fájlból építi fel a kockázati besorolás ellenőrzőlistáját. Szabályzatváltozáskor itt kell "
    "átvezetni a módosítást; programozás nem kell.",
    "",
    "Új tényező: új sor a Tényezők lapon, új (nem használt) azonosítóval, a hatályosság kezdetével.",
    "Megszűnő tényező: ne törölje a sort; írja be a „Hatályos eddig” dátumot, vagy állítsa az „Aktív” oszlopot "
    "„nem”-re. Így a régi besorolások azonosítói értelmezhetők maradnak.",
    "Módosuló tényező: a régi sort zárja le, és vegyen fel új sort új azonosítóval.",
    "A program csak az aktív és a besorolás napján hatályos tényezőket mutatja.",
    "",
    "Hatás: „magas” = magas besorolást von maga után; „alacsony-feltétel” = az alacsony besorolás feltétele.",
    "Mikor vizsgálandó: létesítéskor / fennállás alatt / mindkettő. Felülvizsgálatkor a program a létesítéskori "
    "tényezőket is megmutatja, külön csoportban.",
    "Automatikus előjelölés: ha ki van töltve, a program a nyilvántartás adataiból előjelöli a tényezőt "
    "(a kijelölt vezető a jelölést kiveheti).",
    "",
    "Szabályzatváltozáskor frissítse a Szabályzat lapon a változatot és a hatálybalépés napját. A Teendők nézet "
    "ezután tájékoztatásul jelzi azokat az ügyfeleket, akiknek a legutóbbi besorolása korábbi változat szerint "
    "készült.",
]


def keszit(cel: Path, forras: str = "cégszabályzat", szabalyzat_nev: str = "Cégszabályzat (minta)",
           valtozat: str = "2022.01.01", hatalybalepes: date = date(2022, 1, 1)) -> Path:
    """A kezdő tényezőtáblázat létrehozása a ``cel`` helyen (a meglévő fájlt felülírja)."""
    wb = Workbook()
    fejlec_stilus = dict(font=Font(bold=True, color="FFFFFF"), fill=PatternFill("solid", fgColor="1F4E78"),
                         alignment=Alignment(wrap_text=True, vertical="top"))

    ws = wb.active
    ws.title = TENYEZOK_LAP
    ws.append(TENYEZO_FEJLECEK)
    for azon, szoveg, hatas, mikor, hely, aktiv, auto, megj in TENYEZOK:
        ws.append([azon, szoveg, hatas, mikor, hely.format(forras=forras),
                   datetime(hatalybalepes.year, hatalybalepes.month, hatalybalepes.day), None,
                   IGEN if aktiv else NEM, auto or None, megj or None])
    for c in ws[1]:
        for k, v in fejlec_stilus.items():
            setattr(c, k, v)
    for sor in ws.iter_rows(min_row=2):
        for c in sor:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        sor[5].number_format = sor[6].number_format = "yyyy.mm.dd"
    for betu, szel in zip("ABCDEFGHIJ", (11, 70, 16, 16, 38, 13, 13, 8, 24, 50)):
        ws.column_dimensions[betu].width = szel
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:J{ws.max_row}"
    utolso = 500
    for betu, ertekek in (("C", HATASOK), ("D", MIKOROK), ("H", [IGEN, NEM]), ("I", AUTOMATIKUS_ERTEKEK)):
        dv = DataValidation(type="list", formula1='"' + ",".join(ertekek) + '"', allow_blank=True,
                            showErrorMessage=True, errorTitle="Érvénytelen érték", error="Válasszon a listából.")
        dv.add(f"{betu}2:{betu}{utolso}")
        ws.add_data_validation(dv)
    dv = DataValidation(type="date", operator="greaterThan", formula1="1", allow_blank=True, showErrorMessage=True,
                        errorTitle="Érvénytelen dátum", error="Dátumot adjon meg (pl. 2026.01.01).")
    dv.add(f"F2:G{utolso}")
    ws.add_data_validation(dv)

    wp = wb.create_sheet(PARAMETEREK_LAP)
    wp.append(["Megnevezés", "Érték", "Mértékegység", "Megjegyzés"])
    for sor in PARAMETEREK:
        wp.append(list(sor))
    for c in wp[1]:
        for k, v in fejlec_stilus.items():
            setattr(c, k, v)
    for sor in wp.iter_rows(min_row=2, min_col=2, max_col=2):
        sor[0].number_format = "#,##0"
    for betu, szel in zip("ABCD", (55, 14, 14, 60)):
        wp.column_dimensions[betu].width = szel

    wsz = wb.create_sheet(SZABALYZAT_LAP)
    wsz.append(["Megnevezés", "Érték"])
    wsz.append([SZ_NEV, szabalyzat_nev])
    wsz.append([SZ_VALTOZAT, valtozat])
    wsz.append([SZ_HATALY, datetime(hatalybalepes.year, hatalybalepes.month, hatalybalepes.day)])
    wsz["B4"].number_format = "yyyy.mm.dd"
    wsz["B3"].number_format = "@"  # a változat szöveg (pl. 2022.01.01), ne alakítsa dátummá az Excel
    for c in wsz[1]:
        for k, v in fejlec_stilus.items():
            setattr(c, k, v)
    wsz.column_dimensions["A"].width, wsz.column_dimensions["B"].width = 26, 45

    wu = wb.create_sheet(UTMUTATO_LAP)
    for sor in UTMUTATO:
        wu.append([sor])
    wu["A1"].font = Font(bold=True, size=13)
    wu.column_dimensions["A"].width = 120
    for sor in wu.iter_rows():
        sor[0].alignment = Alignment(wrap_text=True)

    cel = Path(cel)
    cel.parent.mkdir(parents=True, exist_ok=True)
    wb.save(cel)
    return cel
