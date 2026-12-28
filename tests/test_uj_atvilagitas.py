"""Az Új átvilágítás lépés tesztjei: forráskép, ellenőrző adatok, ügyfélmappa, átvétel, felület."""
import json
import shutil
import warnings
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest
from streamlit.testing.v1 import AppTest

from atvilagitas import ellenorzes, ellenorzo_adatok as ea, forraskep as fk, ugyfelmappa as um
from atvilagitas.nyilvantartas.atvetel import atvesz
from meres.elvart import cegkivonat_pdf, ttny_pdf

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"


def _beolvas(ugyfel="Ü-0003"):
    fajlok = [(p.name, p.read_bytes()) for p in (cegkivonat_pdf(ugyfel), ttny_pdf(ugyfel))]
    return ea.dokumentumok_beolvasasa(fajlok)


def _ugyfelek_sora(ut, azon):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(ut)
    ws = wb["Ügyfelek"]
    fej = {c.value: c.column for c in ws[3] if c.value}
    sor = next(r for r in range(4, ws.max_row + 1) if ws.cell(r, 1).value == azon)
    ertekek = {h: ws.cell(sor, c).value for h, c in fej.items()}
    naplo = [[c.value for c in r] for r in wb["Változásnapló"].iter_rows(min_row=4) if r[0].value]
    return ertekek, naplo


# ---------------------------------------------------------------------- forráskép
def test_tipus_felismerese_es_oldalkep():
    ck, tt = cegkivonat_pdf("Ü-0001").read_bytes(), ttny_pdf("Ü-0001").read_bytes()
    assert fk.tipus_felismerese(ck) == fk.CEGKIVONAT
    assert fk.tipus_felismerese(tt) == fk.TTNY
    assert fk.tipus_felismerese(b"nem pdf") is None
    sima, kiemelt = fk.oldalkep(ck, 1), fk.oldalkep(ck, 1, (100, 100, 300, 120))
    assert sima.startswith(b"\x89PNG") and kiemelt != sima
    assert fk.oldalkep(ck, 1) == sima  # a PDF nem változott


# ---------------------------------------------------------------------- beolvasás, ellenőrző adatok
def test_beolvasas_hibak():
    ck = cegkivonat_pdf("Ü-0001")
    _, _, dok, hibak = ea.dokumentumok_beolvasasa([(ck.name, ck.read_bytes()), ("masik.pdf", ck.read_bytes()),
                                                   ("level.pdf", b"%PDF-hibas")])
    assert list(dok) == [fk.CEGKIVONAT] and len(hibak) == 2


def test_adatsorok_es_javitas():
    ck, ttny, _, hibak = _beolvas("Ü-0001")
    assert not hibak
    sorok = ea.adatsorok(ck, ttny)
    nev = next(s for s in sorok if s.megnevezes == "Cégnév")
    assert nev.ertek == "Kékfény Minta Szolgáltató Korlátolt Felelősségű Társaság" and nev.mezo.oldal == 1
    hely = nev.mezo.teglalap
    nev.beallit("  Javított   Név Kft. ")
    assert nev.ertek == "Javított Név Kft." and nev.mezo.teglalap == hely and nev.javitott
    assert ea.javitasok(sorok) == [(fk.CEGKIVONAT, "Cégadatok: Cégnév", nev.kinyert, "Javított Név Kft.")]
    nev.beallit(nev.kinyert)
    assert ea.javitasok(sorok) == []
    assert sum(s.szemely for s in sorok) == 2  # a vezető és a tényleges tulajdonos


def test_osszevetes_a_nyilvantartassal():
    from atvilagitas import hataridok
    adatok = hataridok.beolvas(MINTA)
    ck, ttny, _, _ = _beolvas("Ü-0001")
    assert ea.ugyfel_keresese(adatok["Ügyfelek"], ck, ttny) == "Ü-0001"
    sorok = ea.adatsorok(ck, ttny)
    u = next(x for x in adatok["Ügyfelek"] if x.get("Ügyfél-azonosító") == "Ü-0001")
    sz = [x for x in adatok["Személyek"] if x.get("Ügyfél-azonosító") == "Ü-0001"]
    o = ea.nyilvantartas_oszlopai(sorok, ck, ttny, u, sz, date(2026, 12, 14))
    assert not any(v for _, v in o.values())  # a mintaügyfél adatai egyeznek
    szekhely = next(s for s in sorok if s.megnevezes == "Székhely")
    szekhely.beallit("1111 Budapest, Új utca 2.")
    o = ea.nyilvantartas_oszlopai(sorok, ck, ttny, u, sz, date(2026, 12, 14))
    assert o[szekhely.kulcs] == ("1111 Budapest, Mintakert utca 1.", True)


def test_ugyfel_egyezes():
    assert ellenorzes.ugyfel_egyezes("01-09-990001", "99000017-2-43", "01-09-990001", "99000017-2-41", "Ü-0001") == []
    assert len(ellenorzes.ugyfel_egyezes("01-09-990002", None, "01-09-990001", None, "Ü-0001")) == 1


# ---------------------------------------------------------------------- ügyfélmappa
def test_ugyfelmappa(tmp_path):
    assert um.biztonsagos_nev('Kék/fény: "Minta" Kft. ') == "Kék fény Minta Kft"
    assert um.ugyfel_mappaja(tmp_path, "Ü-0001", "Kékfény Minta Kft.", "X") == tmp_path / "Kékfény Minta Kft"
    meglevo = tmp_path / "kekfeny minta kft"
    meglevo.mkdir()
    assert um.ugyfel_mappaja(tmp_path, "Ü-0001", "Kékfény Minta Kft.", None) == meglevo
    regi = tmp_path / "Régi név" / um.ALMAPPA
    regi.mkdir(parents=True)
    (regi / "20250101_Régi név_Ü-0009_TTNY.pdf").write_bytes(b"x")
    assert um.ugyfel_mappaja(tmp_path, "Ü-0009", "Új Név Kft.", None) == tmp_path / "Régi név"
    nev = um.fajlnev(date(2026, 1, 15), "Adria Minta Kft", "Ü-0003", "cégkivonat")
    assert nev == "20260115_Adria Minta Kft_Ü-0003_cégkivonat.pdf"
    ut, uj = um.ment(tmp_path / "m", nev, b"A")
    assert uj and ut.read_bytes() == b"A"
    assert um.ment(tmp_path / "m", nev, b"A") == (ut, False)  # azonos tartalom: nem készül új
    ut2, uj2 = um.ment(tmp_path / "m", nev, b"B")
    assert uj2 and ut2.name.endswith("_cégkivonat_2.pdf") and ut.read_bytes() == b"A"


# ---------------------------------------------------------------------- átvétel jóváhagyással
def test_atvetel_kezdettel_jovahagyassal_javitassal(tmp_path):
    nyt = tmp_path / "nyt.xlsx"
    shutil.copy(MINTA, nyt)
    ck, ttny, _, _ = _beolvas("Ü-0003")
    sorok = ea.adatsorok(ck, ttny)
    next(s for s in sorok if s.megnevezes == "Ügyiratszám").beallit("ÜA-JAVÍTOTT")
    er = atvesz(nyt, ck, ttny, "Teszt Admin", kezdete=date(2026, 12, 14), jovahagyas=datetime(2026, 12, 14, 10, 30, 12),
                javitasok=ea.javitasok(sorok), ma=date(2026, 12, 14))
    assert er.ugyfel == "Ü-0003" and not er.uj_ugyfel and er.javitasok == 1
    u, naplo = _ugyfelek_sora(nyt, "Ü-0003")
    assert u["Átvilágítás kezdete"] == datetime(2026, 12, 14)
    assert u["Átvilágítást jóváhagyta"] == "Teszt Admin"
    assert u["Jóváhagyás ideje"] == datetime(2026, 12, 14, 10, 30)
    assert u["TTNY ügyiratszám"] == "ÜA-JAVÍTOTT"
    javitas = [n for n in naplo if n[3] == "Ellenőrző nézet"]
    assert len(javitas) == 1 and javitas[0][4] == "TTNY-lekérdezés: Ügyiratszám"
    assert javitas[0][6] == "ÜA-JAVÍTOTT" and javitas[0][7] == "Admin javította (TTNY)"


# ---------------------------------------------------------------------- felület
@pytest.fixture
def kornyezet(tmp_path, monkeypatch):
    nyt = tmp_path / "nyt.xlsx"
    shutil.copy(MINTA, nyt)
    (tmp_path / "02_CLIENTS").mkdir()
    f = tmp_path / "beallitasok.json"
    f.write_text(json.dumps({"nyilvantartas": str(nyt), "ugyfelmappak": str(tmp_path / "02_CLIENTS"),
                             "felhasznalo": "Teszt Admin"}), encoding="utf-8")
    monkeypatch.setenv("ATVILAGITAS_BEALLITASOK", str(f))
    return tmp_path


def _gomb(at, felirat):
    return next(b for b in at.button if b.label == felirat)


def test_felulet_teljes_menet(kornyezet):
    ck, ttny, dok, _ = _beolvas("Ü-0003")
    at = AppTest.from_file(str(GYOKER / "app.py"), default_timeout=60)
    at.switch_page("oldalak/uj_atvilagitas.py")
    at.session_state["ua"] = {"kezdete": date(2026, 12, 14), "ck": ck, "ttny": ttny, "dok": dok, "ugyfel": None,
                              "sorok": ea.adatsorok(ck, ttny), "valasztott": 0}
    at.run()
    assert not at.exception
    uzenetek = [m.value for m in at.markdown]
    assert any("már szerepel a nyilvántartásban (**Ü-0003**)" in u for u in uzenetek)
    regi = next(u for u in uzenetek if "korábbi, mint az átvilágítás kezdete" in u)
    ok_gombok = len([g for g in at.button if g.label == "OK"])
    next(g for g in at.button if g.label == "OK").click().run()  # az üzenet az „OK”-val eltüntethető
    assert len([g for g in at.button if g.label == "OK"]) == ok_gombok - 1 and regi
    assert len(at.image) >= 1 and at.button(key="ua_gomb_0")  # forráskép, kattintható sorok
    at.button(key="ua_gomb_3").click().run()  # sor kijelölése: a szerkesztő és a forrás ezt a mezőt mutatja
    assert at.session_state["ua"]["valasztott"] == 3
    assert at.text_input[0].value == (at.session_state["ua"]["sorok"][3].ertek or "")
    at.button(key="ua_gomb_0").click().run()

    at.text_input[0].input("Adria Minta Logisztikai Kft. (javítva)")
    _gomb(at, "Javítás rögzítése").click()
    at.run()
    assert any("1 kézzel javítva" in m.value for m in at.markdown)

    assert _gomb(at, "Jóváhagyás és beírás").disabled
    at.checkbox[0].check()
    at.run()
    _gomb(at, "Jóváhagyás és beírás").click()
    at.run()
    assert not at.exception, at.exception
    assert "Ü-0003" in at.success[0].value

    u, naplo = _ugyfelek_sora(kornyezet / "nyt.xlsx", "Ü-0003")
    assert u["Név / cégnév"] == "Adria Minta Logisztikai Kft. (javítva)"
    assert u["Átvilágítást jóváhagyta"] == "Teszt Admin"
    mentett = sorted(p.name for p in (kornyezet / "02_CLIENTS").rglob("*.pdf"))
    assert mentett == ["20260115_Adria Minta Kft_Ü-0003_TTNY.pdf", "20260115_Adria Minta Kft_Ü-0003_cégkivonat.pdf"]
    assert (kornyezet / "02_CLIENTS" / "Adria Minta Kft" / um.ALMAPPA).is_dir()

    # ④ keretszerződés és adatlap (kitalált minta-sablonnal)
    _gomb(at, "Keretszerződés és adatlap elkészítése").click()
    at.run()
    assert not at.exception, at.exception
    docx = list((kornyezet / "02_CLIENTS").rglob("*_Ü-0003_keretszerződés_adatlap.docx"))
    assert len(docx) == 1 and docx[0].parent == kornyezet / "02_CLIENTS" / "Adria Minta Kft" / "Szerződés"
    assert any("Kézzel kitöltendő" in w.value for w in at.warning)

    # ⑪ Nyilvántartás: ügyféladatlap, a szerződés újra, adatok módosítása
    at.switch_page("oldalak/nyilvantartas.py")
    at.session_state["nyt_valasztott"] = "Ü-0003"
    at.run()
    assert not at.exception, at.exception
    cimkek = [e.label for e in at.expander]
    assert cimkek[:4] == ["Ügyfél adatai", "Személyek (1)", cimkek[2], "Iratok az ügyfélmappában (3)"]
    assert cimkek[2].startswith("Változásnapló (")
    assert any("legfrissebb cégkivonat és TTNY-lekérdezés" in i.value for i in at.info)
    assert any("1 korábbi kézi javítás alkalmazva" in c.value for c in at.caption)
    _gomb(at, "Szerződés és adatlap elkészítése").click()
    at.run()
    assert not at.exception, at.exception
    assert any("Elkészült" in s.value for s in at.success)

    _gomb(at, "Ellenőrző nézet megnyitása").click()
    at.run()
    assert not at.exception, at.exception
    ua = at.session_state["ua"]
    assert ua["ugyfel"] == "Ü-0003" and ua["korabbi_javitasok"] == 1
    assert ua["ck"].nev.ertek == "Adria Minta Logisztikai Kft. (javítva)"
    assert not any(s.javitott for s in ua["sorok"])  # a korábbi javítás nem naplózódik újra


def test_iratok_es_legfrissebb_pdfek(tmp_path):
    mappa = tmp_path / "Minta Kft"
    hely = mappa / um.ALMAPPA
    hely.mkdir(parents=True)
    ck = cegkivonat_pdf("Ü-0001").read_bytes()
    (hely / "20250101_Minta Kft_Ü-0001_cégkivonat.pdf").write_bytes(ck)
    (hely / "20260101_Minta Kft_Ü-0001_cégkivonat.pdf").write_bytes(ck)
    (hely / "okmany.jpg").write_bytes(b"x")
    (mappa / um.SZERZODES_MAPPA / "20260102_Minta Kft_Ü-0001_keretszerződés_adatlap.docx").write_bytes(b"x")
    (mappa / um.SZERZODES_MAPPA / "~$zárolás.docx").write_bytes(b"x")
    nevek = [f.name for f in um.iratok(mappa)]
    assert nevek[0].endswith("keretszerződés_adatlap.docx") and len(nevek) == 4
    pdfek = um.legfrissebb_pdfek(mappa)
    assert list(pdfek) == [fk.CEGKIVONAT] and pdfek[fk.CEGKIVONAT].name.startswith("20260101")
    assert um.iratok(tmp_path / "nincs") == [] and um.legfrissebb_pdfek(tmp_path / "nincs") == {}


def test_korabbi_javitasok_alkalmazasa():
    ck, ttny, _, _ = _beolvas("Ü-0003")
    sorok = ea.adatsorok(ck, ttny)
    s = next(s for s in sorok if s.megnevezes == "Ügyiratszám")
    naplo = [{"Ügyfél-azonosító": "Ü-0003", "Lap": "Ellenőrző nézet", "Mező": f"{s.csoport}: {s.megnevezes}",
              "Régi érték": s.kinyert, "Új érték": "ELSŐ", "Forrás": "Admin javította (TTNY)"},
             {"Ügyfél-azonosító": "Ü-0003", "Lap": "Ellenőrző nézet", "Mező": f"{s.csoport}: {s.megnevezes}",
              "Régi érték": s.kinyert, "Új érték": "MÁSODIK", "Forrás": "Admin javította (TTNY)"},
             {"Ügyfél-azonosító": "Ü-0003", "Lap": "Ellenőrző nézet", "Mező": f"{s.csoport}: {s.megnevezes}",
              "Régi érték": "más kinyert érték", "Új érték": "NEM", "Forrás": "Admin javította (TTNY)"},
             {"Ügyfél-azonosító": "Ü-0001", "Lap": "Ellenőrző nézet", "Mező": f"{s.csoport}: {s.megnevezes}",
              "Régi érték": s.kinyert, "Új érték": "MÁS ÜGYFÉL", "Forrás": "Admin javította (TTNY)"}]
    assert ea.korabbi_javitasok_alkalmazasa(sorok, naplo, "Ü-0003") == 1
    assert s.ertek == "MÁSODIK" and not s.javitott and ea.javitasok(sorok) == []
