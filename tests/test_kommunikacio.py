"""A Kommunikáció lépés (⑦) tesztjei: levélszövegek, okmánylista, .eml melléklettel, rögzítés, felület."""
import email
import json
import shutil
import warnings
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest
from streamlit.testing.v1 import AppTest

from atvilagitas import hataridok, levelek
from atvilagitas.nyilvantartas import kikuldes
from atvilagitas import naptar

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
MA = date(2026, 12, 14)


@pytest.fixture
def nyt(tmp_path):
    ut = tmp_path / "nyt.xlsx"
    shutil.copy(MINTA, ut)
    return ut


def _szemelyek(ugyfel, ut=MINTA):
    return [s for s in hataridok.beolvas(ut)["Személyek"] if s.get("Ügyfél-azonosító") == ugyfel]


def _ugyfel(ut, azon):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        ws = openpyxl.load_workbook(ut)["Ügyfelek"]
    fej = {c.value: c.column for c in ws[3] if c.value}
    sor = next(r for r in range(4, ws.max_row + 1) if ws.cell(r, 1).value == azon)
    return {h: ws.cell(sor, c).value for h, c in fej.items()}


# ---------------------------------------------------------------------- levélszövegek
def test_levelszoveg_mintabol_es_feltetel(tmp_path):
    mappa = tmp_path / "levelek"
    lv = levelek.kitolt(levelek.SZERZODES, mappa, **{"ügyfél": "Tölgyfa Minta Kft.", "feladó": "Teszt Partner",
                                                     "okmánylista": ""})
    assert (mappa / "szerzodes_kikuldes.txt").exists() and (mappa / "_útmutató.txt").exists()
    assert lv.targy == "Keretszerződés és ügyfél-átvilágítási adatlap – Tölgyfa Minta Kft."
    assert "lakcímkártya" not in lv.szoveg and "[ha" not in lv.szoveg and lv.szoveg.endswith("Teszt Partner\n")
    assert not lv.ismeretlen
    lv = levelek.kitolt(levelek.SZERZODES, mappa, **{"ügyfél": "T", "feladó": "P", "okmánylista": "- Kovács"})
    assert "lakcímkártyája első oldalának másolatát" in lv.szoveg and "\n- Kovács\n" in lv.szoveg

    # a cég szerkesztheti: a módosított szöveg érvényesül, az ismeretlen hely jelzést kap
    f = mappa / "okmanybekeres.txt"
    levelek.fajl(levelek.OKMANYBEKERES, mappa)
    f.write_text("Tárgy: Okmányok – {ügyfél}\n---\nKedves {megszólítás}!\n{okmánylista}\n", encoding="utf-8")
    lv = levelek.kitolt(levelek.OKMANYBEKERES, mappa, **{"ügyfél": "X", "okmánylista": "- A"})
    assert lv.targy == "Okmányok – X" and lv.ismeretlen == ["megszólítás"]
    f.write_text("Okmányok\nszöveg", encoding="utf-8")
    with pytest.raises(ValueError, match="Tárgy"):
        levelek.kitolt(levelek.OKMANYBEKERES, mappa)


def test_okmanylista():
    sz = _szemelyek("Ü-0002")  # Teszt Gábor 2031-ig érvényes, Teszt Anna 2026. 12. 20-án lejár
    assert [levelek.okmany_allapota(s, MA) for s in sz] == [None, "hamarosan lejár: 2026.12.20."]
    azon = [s["Személy-azonosító"] for s in sz]
    assert levelek.okmanylista(sz, azon[1:], MA) == "- Teszt Anna (az okmány hamarosan lejár)"
    sz = _szemelyek("Ü-0006")  # Hárs Minta Klára okmánya lejárt
    assert levelek.okmany_allapota(sz[0], MA).startswith("lejárt")
    assert "(a korábban megküldött okmány lejárt)" in levelek.okmanylista(sz, [sz[0]["Személy-azonosító"]], MA)
    sz = _szemelyek("Ü-0004")  # új ügyfél: nincs rögzített okmány; a „nem szükséges” kimarad
    assert levelek.okmany_allapota(sz[0], MA) == "nincs érvényes okmány rögzítve"
    sz[1]["Megjegyzés"] = "Okmánymásolat nem szükséges"
    assert levelek.okmany_allapota(sz[1], MA) is None


def test_eml_melleklettel_es_szerzodesfajlok(tmp_path):
    hely = tmp_path / "Tölgyfa Minta Kft" / "Szerződés"
    hely.mkdir(parents=True)
    regi = hely / "20261201_Tölgyfa Minta Kft_Ü-0004_keretszerződés_adatlap.docx"
    uj = hely / "20261214_Tölgyfa Minta Kft_Ü-0004_keretszerződés_adatlap.docx"
    for f in (regi, uj, hely / "20261214_Tölgyfa Minta Kft_Ü-0004_aláírt_keretszerződés_adatlap.pdf",
              hely / "~$20261214_Tölgyfa Minta Kft_Ü-0004_keretszerződés_adatlap.docx"):
        f.write_bytes(b"PK docx " + f.name.encode())
    assert levelek.szerzodesfajlok(hely.parent, "Ü-0004") == [uj, regi]

    m = email.message_from_bytes(levelek.eml("Tárgy", "Szöveg ő", "ugyfel@minta.example", "admin@minta.example",
                                             [uj]))
    assert m["X-Unsent"] == "1" and m["To"] == "ugyfel@minta.example" and m["Cc"] == "admin@minta.example"
    mell = [r for r in m.walk() if r.get_filename()]
    assert len(mell) == 1 and mell[0].get_filename() == uj.name and mell[0].get_payload(decode=True) == uj.read_bytes()
    assert "officedocument" in mell[0].get_content_type()
    assert "CC" not in str(email.message_from_bytes(levelek.eml("T", "S", "a@b.example")).keys()).upper()


# ---------------------------------------------------------------------- nyilvántartás
def test_rogzites(nyt):
    kikuldes.szerzodes_kikuldve(nyt, "Teszt Admin", "Ü-0004", MA, ["Kovács Minta Bence"])
    u = _ugyfel(nyt, "Ü-0004")
    assert u["Adatlap kiküldve"] == datetime(2026, 12, 14)
    assert u["Megjegyzés"].endswith("2026.12.14.: okmánymásolat bekérve a szerződéssel (Kovács Minta Bence)")
    kikuldes.okmanybekeres_kikuldve(nyt, "Teszt Admin", "Ü-0006", ["Hárs Minta Klára"], MA)
    assert _ugyfel(nyt, "Ü-0006")["Megjegyzés"].endswith("2026.12.14.: okmánybekérés kiküldve (Hárs Minta Klára)")
    naplo = hataridok.beolvas(nyt, ("Változásnapló",))["Változásnapló"]
    assert sum(n.get("Forrás") == kikuldes.FORRAS for n in naplo) == 3
    a = {x.azonosito: x for x in hataridok.szamol(hataridok.beolvas(nyt), MA)}
    assert any(t.szoveg == hataridok.ADATLAP for t in a["Ü-0004"].teendok)  # várjuk az aláírt adatlapot


# ---------------------------------------------------------------------- felület
@pytest.fixture
def kornyezet(tmp_path, nyt, monkeypatch):
    # Ü-0004: elkészült a szerződés, de a kiküldése még nincs rögzítve
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(nyt)
    ws = wb["Ügyfelek"]
    oszl = next(c.column for c in ws[3] if c.value == "Adatlap kiküldve")
    sor = next(r for r in range(4, 20) if ws.cell(r, 1).value == "Ü-0004")
    ws.cell(sor, oszl).value = None
    wb.save(nyt)
    hely = tmp_path / "02_CLIENTS" / "Tölgyfa Minta Kft" / "Szerződés"
    hely.mkdir(parents=True)
    (hely / "20261214_Tölgyfa Minta Kft_Ü-0004_keretszerződés_adatlap.docx").write_bytes(b"PK minta")
    f = tmp_path / "beallitasok.json"
    f.write_text(json.dumps({"nyilvantartas": str(nyt), "ugyfelmappak": str(tmp_path / "02_CLIENTS"),
                             "felhasznalo": "Teszt Partner", "admin_email": "admin@minta.example",
                             "levelszovegek": str(tmp_path / "levelek")}), encoding="utf-8")
    monkeypatch.setenv("ATVILAGITAS_BEALLITASOK", str(f))
    return tmp_path


def test_felulet(kornyezet, nyt):
    at = AppTest.from_file(str(GYOKER / "app.py"), default_timeout=60)
    at.switch_page("oldalak/kommunikacio.py")
    at.run()
    assert not at.exception, at.exception
    valaszto = at.selectbox(key="ko_valaszto")
    cimke = next(o for o in valaszto.options if o.startswith("Ü-0004"))
    assert "a szerződés kiküldésre vár" in cimke
    assert any(o.startswith("Ü-0006") and "okmány" in o for o in valaszto.options)
    valaszto.select(cimke).run()
    assert not at.exception, at.exception
    assert at.radio(key="ko_tipus_Ü-0004").value == levelek.SZERZODES
    assert at.text_input(key="ko_cc_Ü-0004").value == "admin@minta.example"
    szoveg = next(x for x in at.text_area if x.key.startswith("ko_szoveg_Ü-0004")).value
    assert "Kovács Minta Bence" in szoveg and "Régi Teszt Lajos" in szoveg and "Teszt Partner" in szoveg

    # Régi Teszt Lajostól nem kérünk okmányt
    next(c for c in at.checkbox if "Régi Teszt Lajos" in c.label).uncheck().run()
    szoveg = next(x for x in at.text_area if x.key.startswith("ko_szoveg_Ü-0004")).value
    assert "Régi Teszt Lajos" not in szoveg
    next(b for b in at.button if b.label == "Elküldtem – rögzítés a nyilvántartásban").click().run()
    assert not at.exception, at.exception
    u = _ugyfel(nyt, "Ü-0004")
    assert u["Adatlap kiküldve"].date() == naptar.ma()
    assert "(Kovács Minta Bence)" in u["Megjegyzés"]


def test_szerzodes_kikuldesre_var(tmp_path):
    """Kiküldendő a szerződés, ha még nem küldtük ki, vagy a legújabb a legutóbbi kiküldés után készült."""
    def f(nap):
        ut = tmp_path / f"{nap:%Y%m%d}_Minta Kft_Ü-0001_keretszerződés_adatlap.docx"
        ut.write_bytes(b"x")
        return ut
    regi = f(date(2024, 1, 20))
    assert not levelek.szerzodes_kikuldesre_var(None, [])
    assert levelek.szerzodes_kikuldesre_var(None, [regi])
    assert not levelek.szerzodes_kikuldesre_var(datetime(2024, 1, 22), [regi])
    uj = f(date(2026, 12, 15))
    assert levelek.szerzodes_kikuldesre_var(datetime(2024, 1, 22), [uj, regi])
    assert not levelek.szerzodes_kikuldesre_var(date(2026, 12, 15), [uj, regi])   # aznap kiküldve
