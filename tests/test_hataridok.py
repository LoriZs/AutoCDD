"""A teendőszámítás tesztjei: szabályonként, valamint összevetés az Excel által számolt értékekkel."""
import json
import os
import shutil
import subprocess
from datetime import date, datetime
from pathlib import Path

import pytest

from atvilagitas import hataridok as h

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
MA = date(2026, 12, 14)


def _ugyfel(**kw):
    alap = {"Ügyfél-azonosító": "Ü-0001", "Ügyfél típusa": "jogi személy", "Név / cégnév": "Minta Kft.",
            "TTNY-lekérdezés ideje": date(2026, 1, 5)}
    alap.update(kw)
    return alap


def _szamol(ugyfel, szemelyek=(), besorolasok=None):
    if besorolasok is None:
        besorolasok = [{"Ügyfél-azonosító": "Ü-0001", "Besorolás / felülvizsgálat dátuma": date(2026, 6, 1),
                        "Megállapított kockázati szint": "normál"}]
    adatok = {"Ügyfelek": [ugyfel], "Személyek": [{"Ügyfél-azonosító": "Ü-0001", **s} for s in szemelyek],
              "Kockázati besorolások": besorolasok}
    return h.szamol(adatok, MA)[0]


def _szovegek(a):
    return [t.szoveg for t in a.teendok]


def test_rendben_levo_ugyfel():
    a = _szamol(_ugyfel(), [{"Kiemelt közszereplő": "nem"}])
    assert a.teendok == [] and a.allapot == "Rendben"


def test_edate_es_workday():
    assert h.edate(date(2024, 2, 29), 12) == date(2025, 2, 28)
    assert h.edate(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert h.workday(date(2026, 12, 11), 5) == date(2026, 12, 18)  # péntek + 5 munkanap
    assert h.workday(date(2026, 12, 12), 1) == date(2026, 12, 14)  # szombatról hétfő


def test_hianyzo_adatok():
    a = _szamol(_ugyfel(**{"Adatlap kiküldve": date(2026, 12, 1), "TTNY-lekérdezés ideje": None}),
                [{"Kiemelt közszereplő": None}], besorolasok=[])
    assert _szovegek(a) == [h.ADATLAP, h.TTNY_HIANY, h.BESOROLAS, h.KOZSZEREPLO]
    assert all(t.surgos for t in a.teendok)


def test_maganszemelynel_nem_kell_ttny():
    a = _szamol(_ugyfel(**{"Ügyfél típusa": "magánszemély", "TTNY-lekérdezés ideje": None}))
    assert h.TTNY_HIANY not in _szovegek(a)


def test_elteres_es_hatarido():
    a = _szamol(_ugyfel(**{"Eltérés a TTNY-től (Admin jelöli)": "eltérés",
                           "Eltérés megállapítva (dátum)": date(2026, 12, 11)}))
    assert _szovegek(a) == [h.ELTERESJELZES]
    assert a.elteresjelzes_hatarideje == date(2026, 12, 18)
    b = _szamol(_ugyfel(**{"Eltérés a TTNY-től (Admin jelöli)": "eltérés"}))
    assert _szovegek(b) == [h.ELTERES_DATUM, h.ELTERESJELZES]
    c = _szamol(_ugyfel(**{"Eltérés a TTNY-től (Admin jelöli)": "eltérés",
                           "Eltérés megállapítva (dátum)": date(2026, 12, 11),
                           "Eltérésjelzés beküldve": date(2026, 12, 14)}))
    assert c.teendok == []


def test_felulvizsgalat_es_okmany():
    lejart = [{"Ügyfél-azonosító": "Ü-0001", "Besorolás / felülvizsgálat dátuma": date(2025, 12, 1),
               "Megállapított kockázati szint": "normál"}]
    a = _szamol(_ugyfel(), [{"Kiemelt közszereplő": "nem", "Okmány érvényessége": date(2026, 12, 1)}], lejart)
    assert _szovegek(a) == [h.FELULV_LEJART, h.OKMANY_LEJART]
    kozel = [{"Ügyfél-azonosító": "Ü-0001", "Besorolás / felülvizsgálat dátuma": date(2026, 1, 13),
              "Megállapított kockázati szint": "normál"}]
    b = _szamol(_ugyfel(), [{"Kiemelt közszereplő": "nem", "Okmány érvényessége": date(2027, 1, 13)}], kozel)
    assert _szovegek(b) == [h.FELULV_30, h.OKMANY_30]
    assert all(t.hamarosan and not t.surgos for t in b.teendok)


def test_indoklas_kell_alacsony_es_valtozott_szintnel():
    besor = [{"Ügyfél-azonosító": "Ü-0001", "Besorolás / felülvizsgálat dátuma": date(2026, 3, 1),
              "Megállapított kockázati szint": "normál"},
             {"Ügyfél-azonosító": "Ü-0001", "Besorolás / felülvizsgálat dátuma": date(2026, 6, 1),
              "Megállapított kockázati szint": "magas"}]
    a = _szamol(_ugyfel(), [{"Kiemelt közszereplő": "nem"}], besor)
    assert _szovegek(a) == [h.INDOKLAS] and a.kockazati_szint == "magas"
    besor[1]["Indoklás"] = "Új tulajdonos."
    assert _szamol(_ugyfel(), [{"Kiemelt közszereplő": "nem"}], besor).teendok == []


def test_szankcio_es_hatarozott_szerzodes():
    a = _szamol(_ugyfel(**{"Szankciós találat": "igen", "Szerződés időtartama": "határozott",
                           "Határozott idő vége": date(2027, 1, 10)}), [{"Kiemelt közszereplő": "nem"}])
    assert _szovegek(a) == [h.SZANKCIO, h.SZERZODES]


def test_adatlapra_var():
    """Újraküldés meglévő ügyfélnek: a visszaérkezés korábbi a (legutóbbi) kiküldésnél (a v7 képlete szerint)."""
    assert not h.adatlapra_var(None, None) and not h.adatlapra_var("", date(2024, 2, 5))
    assert h.adatlapra_var(date(2026, 12, 1), None) and h.adatlapra_var(date(2026, 12, 1), "")
    assert h.adatlapra_var(datetime(2026, 12, 1), datetime(2024, 2, 5))       # korábbi: az újat várjuk
    assert not h.adatlapra_var(date(2026, 12, 1), date(2026, 12, 1))          # azonos nap: visszaérkezett
    assert not h.adatlapra_var(date(2026, 12, 1), date(2026, 12, 9))          # későbbi: visszaérkezett


def test_ujrakuldott_adatlap_teendo():
    ujra = _szamol(_ugyfel(**{"Adatlap kiküldve": date(2026, 12, 10),
                              "Aláírt adatlap visszaérkezett": date(2024, 2, 5)}), [{"Kiemelt közszereplő": "nem"}])
    assert _szovegek(ujra) == [h.ADATLAP]
    vissza = _szamol(_ugyfel(**{"Adatlap kiküldve": date(2026, 12, 10),
                                "Aláírt adatlap visszaérkezett": date(2026, 12, 12)}), [{"Kiemelt közszereplő": "nem"}])
    assert vissza.teendok == []


def test_megszunt_ugyfel():
    regi = _szamol(_ugyfel(**{"Üzleti kapcsolat megszűnése": date(2018, 12, 1), "TTNY-lekérdezés ideje": None}))
    assert _szovegek(regi) == [h.MEGORZES] and regi.allapot == "Teendő"
    friss = _szamol(_ugyfel(**{"Üzleti kapcsolat megszűnése": date(2025, 1, 1), "TTNY-lekérdezés ideje": None}))
    assert friss.teendok == [] and friss.allapot == "Megszűnt"
    assert friss.megorzes_vege == date(2033, 1, 1)


def test_minta_nyilvantartas_szamlalok():
    allapotok = h.szamol(h.beolvas(MINTA), MA)
    assert [a.azonosito for a in allapotok] == [f"Ü-000{i}" for i in range(1, 8)]
    sz = h.szamlalok(allapotok)
    assert sz["Aktív ügyfelek"] == 6 and sz["Törlendő (megőrzési idő lejárt)"] == 1


def _van_excel() -> bool:
    if os.name != "nt" or not shutil.which("powershell"):
        return False
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "[type]::GetTypeFromProgID('Excel.Application') -ne $null"],
                       capture_output=True, text=True)
    return r.stdout.strip() == "True"


@pytest.mark.skipif(not _van_excel(), reason="Az összevetéshez Microsoft Excel kell")
def test_egyezik_az_excel_kepleteivel(tmp_path):
    """A Python-számítás ugyanazt adja, mint a munkafüzet képletei (az Excel számolja, mai dátummal)."""
    _osszevet_excellel(MINTA, tmp_path)


@pytest.mark.skipif(not _van_excel(), reason="Az összevetéshez Microsoft Excel kell")
def test_ujrakuldes_egyezik_az_excel_kepletevel(tmp_path):
    """Újraküldés: Ü-0001-nek (2024-ben visszaérkezett adatlap) új adatlapot küldünk, Ü-0002-nél a kiküldés és a
    visszaérkezés napja azonos. A v7 képlete és a program ugyanazt a teendőt adja."""
    import openpyxl
    ut = tmp_path / "ujrakuldes.xlsx"
    shutil.copy2(MINTA, ut)
    wb = openpyxl.load_workbook(ut)
    ws = wb["Ügyfelek"]
    oszlop = {" ".join(str(c.value).split()): c.column for c in ws[h.FEJLEC_SOR] if c.value}
    sorok = {ws.cell(r, 1).value: r for r in range(h.FEJLEC_SOR + 1, ws.max_row + 1) if ws.cell(r, 1).value}
    ws.cell(sorok["Ü-0001"], oszlop["Adatlap kiküldve"], datetime(2026, 12, 10))
    ws.cell(sorok["Ü-0002"], oszlop["Adatlap kiküldve"],
            ws.cell(sorok["Ü-0002"], oszlop["Aláírt adatlap visszaérkezett"]).value)
    wb.save(ut)
    python = _osszevet_excellel(ut, tmp_path)
    assert h.ADATLAP in [t.szoveg for t in python["Ü-0001"].teendok]
    assert h.ADATLAP not in [t.szoveg for t in python["Ü-0002"].teendok]


def _osszevet_excellel(ut: Path, tmp_path: Path) -> dict:
    ki = tmp_path / "excel.json"
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(GYOKER / "tests" / "eszkozok" / "excel_ertekek.ps1"), str(ut), str(ki)],
                   check=True, timeout=180)
    excel = json.loads(ki.read_text(encoding="utf-8-sig"))
    python = {a.azonosito: a for a in h.szamol(h.beolvas(ut), date.today())}
    for s in excel["ugyfelek"]:
        p = python[s["azonosito"]]
        excel_teendok = s["teendok"].strip().replace(h.KOZSZEREPLO_V6, h.KOZSZEREPLO)  # v6-os munkafüzetnél
        assert (p.teendok_szovege.strip(), p.allapot) == (excel_teendok, s["allapot"]), s["azonosito"]
    assert {k: str(v) for k, v in h.szamlalok(list(python.values())).items()} == excel["szamlalok"]
    return python
