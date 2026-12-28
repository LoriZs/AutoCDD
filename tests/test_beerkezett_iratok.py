"""A Beérkezett iratok lépés (⑧/b, ⑨) tesztjei: ellenőrzőlista, besorolás, nyilvántartás, felület."""
import email
import json
import shutil
import warnings
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest
from streamlit.testing.v1 import AppTest

from atvilagitas import hataridok
from atvilagitas import iratok as ir
from atvilagitas import ugyfelmappa as um
from atvilagitas.nyilvantartas import beerkezes

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
MA = date(2026, 12, 14)


def _szemelyek(ut, ugyfel):
    return [s for s in hataridok.beolvas(ut)["Személyek"] if s.get("Ügyfél-azonosító") == ugyfel]


def _lap(ut, lap, kulcs_fejlec, kulcs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(ut)
    ws = wb[lap]
    fej = {c.value: c.column for c in ws[3] if c.value}
    sor = next(r for r in range(4, ws.max_row + 1) if ws.cell(r, fej[kulcs_fejlec]).value == kulcs)
    return {h: ws.cell(sor, c).value for h, c in fej.items()}


@pytest.fixture
def nyt(tmp_path):
    ut = tmp_path / "nyt.xlsx"
    shutil.copy(MINTA, ut)
    return ut


# ---------------------------------------------------------------------- ellenőrzőlista, elnevezés
def test_elnevezes_es_ellenorzolista(tmp_path):
    mappa = tmp_path / "Napkorong Minta Kft"
    sz = _szemelyek(MINTA, "Ü-0002")
    t = ir.ellenorzolista(mappa, "Ü-0002", sz, MA)
    assert [x.allapot for x in t] == [ir.HIANYZIK, ir.HIANYZIK, ir.HIANYZIK] and not ir.hianytalan(t)

    ut, uj = ir.ment(mappa, "Ü-0002", ir.ALAIRT, "scan.PDF", b"a", MA)
    assert uj and ut == mappa / "Szerződés" / "20261214_Napkorong Minta Kft_Ü-0002_aláírt_keretszerződés_adatlap.pdf"
    ir.ment(mappa, "Ü-0002", ir.OKMANY, "1.jpg", b"g", MA, szemely="Teszt Gábor")
    ir.ment(mappa, "Ü-0002", ir.OKMANY, "2.jpg", b"a", MA, szemely="Teszt Anna")
    ir.ment(mappa, "Ü-0002", ir.OKMANY, "3.jpg", b"masik", MA, szemely="Teszt Anna")  # _2 végződés
    ir.ment(mappa, "Ü-0002", ir.EGYEB, "s.pdf", b"s", MA, leiras="cégstruktúra")
    t = ir.ellenorzolista(mappa, "Ü-0002", sz, MA)
    assert [x.allapot for x in t] == [ir.MEGVAN, ir.MEGVAN, ir.HAMAROSAN]  # Teszt Anna útlevele 12. 20-án lejár
    assert len(t[2].fajlok) == 2 and ir.hianytalan(t)
    assert ir.ellenorzolista(mappa, "Ü-0002", sz, date(2026, 12, 21))[2].allapot == ir.LEJART
    assert (mappa / um.ALMAPPA / "20261214_Napkorong Minta Kft_Ü-0002_egyéb_cégstruktúra.pdf").exists()
    assert ir.besorolatlan(mappa, "Ü-0002") == []


def test_rogzitendo_es_nem_szukseges(tmp_path):
    mappa = tmp_path / "Tölgyfa Minta Kft"
    sz = _szemelyek(MINTA, "Ü-0004")  # Kovács Minta Bence (okmányadat nélkül), Régi Teszt Lajos
    ir.ment(mappa, "Ü-0004", ir.OKMANY, "x.pdf", b"x", MA, szemely="Kovács Minta Bence")
    sz[1]["Megjegyzés"] = "valami; " + ir.NEM_SZUKSEGES
    t = ir.ellenorzolista(mappa, "Ü-0004", sz, MA)
    assert [x.allapot for x in t] == [ir.HIANYZIK, ir.ROGZITENDO, ir.NEM_KELL]
    assert ir.hianyzo_tetelek(t) == ["az aláírt keretszerződés és ügyfél-átvilágítási adatlap"]


def test_adatlap_a_nyilvantartas_szerint(tmp_path):
    mappa = tmp_path / "Kékfény Minta Kft"
    sz = _szemelyek(MINTA, "Ü-0001")
    u = {"Aláírt adatlap visszaérkezett": datetime(2024, 2, 5), "Adatlap helye (fájl)": None}
    t = ir.ellenorzolista(mappa, "Ü-0001", sz, MA, u)
    assert t[0].allapot == ir.NYILVANTARTAS_SZERINT and not t[0].hiany and "2024.02.05." in t[0].megjegyzes
    assert "aláírt keretszerződés" not in " ".join(ir.hianyzo_tetelek(t))
    regi = tmp_path / "regi_adatlap_alairt.pdf"
    regi.write_bytes(b"x")
    u["Adatlap helye (fájl)"] = f'"{regi}"'
    t = ir.ellenorzolista(mappa, "Ü-0001", sz, MA, u)
    assert t[0].allapot == ir.MEGVAN and t[0].fajlok == [regi]
    assert ir.ellenorzolista(mappa, "Ü-0001", sz, MA, {})[0].allapot == ir.HIANYZIK


def test_ujrakuldott_adatlap_ellenorzolista(tmp_path):
    """Meglévő ügyfélnek újra kiküldött adatlap: a régi aláírt példány nem számít „megvan”-nak, a kiküldés óta
    érkezett igen."""
    mappa = tmp_path / "Kékfény Minta Kft"
    hely = mappa / um.SZERZODES_MAPPA
    hely.mkdir(parents=True)
    regi = hely / um.fajlnev(date(2024, 2, 5), "Kékfény Minta Kft", "Ü-0001", ir.ALAIRT_JEL)
    regi.write_bytes(b"r")
    sz = _szemelyek(MINTA, "Ü-0001")
    u = {"Adatlap kiküldve": datetime(2026, 12, 10), "Aláírt adatlap visszaérkezett": datetime(2024, 2, 5),
         "Adatlap helye (fájl)": str(regi)}
    t = ir.ellenorzolista(mappa, "Ü-0001", sz, MA, u)
    assert t[0].allapot == ir.HIANYZIK and t[0].fajlok == []
    assert t[0].megjegyzes == "új adatlap kiküldve: 2026.12.10.; az előző visszaérkezett: 2024.02.05."
    assert "aláírt keretszerződés" in " ".join(ir.hianyzo_tetelek(t))
    uj = hely / um.fajlnev(date(2026, 12, 14), "Kékfény Minta Kft", "Ü-0001", ir.ALAIRT_JEL)
    uj.write_bytes(b"u")
    t = ir.ellenorzolista(mappa, "Ü-0001", sz, MA, u)
    assert t[0].allapot == ir.MEGVAN and t[0].fajlok == [uj]
    # a visszaérkezés rögzítése után a szokásos szabály: minden aláírt példány megvan
    u["Aláírt adatlap visszaérkezett"] = datetime(2026, 12, 14)
    assert ir.ellenorzolista(mappa, "Ü-0001", sz, MA, u)[0].allapot == ir.MEGVAN


def test_besorolas(tmp_path):
    mappa = tmp_path / "M"
    (mappa / um.ALMAPPA).mkdir(parents=True)
    f = mappa / um.ALMAPPA / "IMG_0001.jpg"
    f.write_bytes(b"k")
    assert ir.besorolatlan(mappa, "Ü-0001") == [f]
    uj = ir.besorol(mappa, "Ü-0001", f, ir.OKMANY, "Minta Péter")
    assert not f.exists() and uj.name.endswith("_M_Ü-0001_okmány_Minta Péter.jpg")
    assert ir.besorolatlan(mappa, "Ü-0001") == []


def test_emlekezteto_es_eml(tmp_path):
    t = [ir.Tetel("Aláírt szerződés és adatlap", ir.HIANYZIK, []),
         ir.Tetel("Okmánymásolat – Teszt Anna", ir.LEJART, [], szemely_nev="Teszt Anna"),
         ir.Tetel("Okmánymásolat – Teszt Gábor", ir.MEGVAN, [], szemely_nev="Teszt Gábor")]
    targy, szoveg = ir.emlekezteto("Napkorong Minta Kft.", t, "Teszt Admin", tmp_path / "levelek")
    assert "Napkorong Minta Kft." in targy and "Teszt Gábor" not in szoveg
    assert "- az aláírt keretszerződés" in szoveg and szoveg.endswith("Admin\n")
    assert f"Teszt Anna {ir.OKMANYMASOLAT} (a korábban megküldött okmány lejárt)" in szoveg
    m = email.message_from_bytes(ir.eml(targy, szoveg, "a@b.example"))
    assert m["X-Unsent"] == "1" and m["To"] == "a@b.example" and "Teszt Anna" in m.get_payload(decode=True).decode()
    assert ir.emailcimek(MINTA, "Ü-0002") == ["gabor.teszt@napkorong-minta.example"]


# ---------------------------------------------------------------------- nyilvántartás
def test_nyilvantartas_irasa(nyt):
    sz = _szemelyek(nyt, "Ü-0004")
    beerkezes.okmany(nyt, "Teszt Admin", "Ü-0004", sz[0]["Személy-azonosító"], "útlevél", date(2031, 1, 31),
                     azonositas=MA)
    beerkezes.nem_szukseges_beallit(nyt, "Teszt Admin", "Ü-0004", sz[1]["Személy-azonosító"], True)
    azon, _ = beerkezes.uj_szemely(nyt, "Teszt Admin", "Ü-0004", "Új Minta Tulajdonos", "tényleges tulajdonos",
                                   "a)", 100)
    beerkezes.dontes(nyt, "Teszt Admin", "Ü-0004", hianytalan=True, visszaerkezett=MA, adatlap_helye="C:/x.pdf",
                     elteres="eltérés", adatlap_szerinti_tt="Új Minta Tulajdonos (100%)", ma=MA)
    beerkezes.emlekezteto_rogzitese(nyt, "Teszt Admin", "Ü-0001", ["Teszt X okmánya"], MA)

    k = _lap(nyt, "Személyek", "Személy-azonosító", sz[0]["Személy-azonosító"])
    assert (k["Okmány típusa"], k["Okmány érvényessége"], k["Azonosítás dátuma"]) == \
        ("útlevél", datetime(2031, 1, 31), datetime(2026, 12, 14))
    assert ir.NEM_SZUKSEGES in _lap(nyt, "Személyek", "Személy-azonosító", sz[1]["Személy-azonosító"])["Megjegyzés"]
    uj = _lap(nyt, "Személyek", "Személy-azonosító", azon)
    assert (uj["Név"], uj["Ügyfél-azonosító"], uj["Adatforrás"]) == ("Új Minta Tulajdonos", "Ü-0004", "adatlap")
    u = _lap(nyt, "Ügyfelek", "Ügyfél-azonosító", "Ü-0004")
    assert u["Aláírt adatlap visszaérkezett"] == datetime(2026, 12, 14) and u["Adatlap helye (fájl)"] == "C:/x.pdf"
    assert u["Eltérés a TTNY-től (Admin jelöli)"] == "eltérés" and u["Eltérés megállapítva (dátum)"] == datetime(2026, 12, 14)
    assert "hiánypótlási emlékeztető kiküldve (Teszt X okmánya)" in _lap(nyt, "Ügyfelek", "Ügyfél-azonosító",
                                                                       "Ü-0001")["Megjegyzés"]
    # a teendők: az aláírt adatlap már nem hiányzik; az eltérés miatt eltérésjelzés kell
    allapot = next(a for a in hataridok.szamol(hataridok.beolvas(nyt), MA) if a.azonosito == "Ü-0004")
    szovegek = [t.szoveg for t in allapot.teendok]
    assert hataridok.ADATLAP not in szovegek and hataridok.ELTERESJELZES in szovegek
    # a „nem szükséges” jelölés visszavonható, a többi megjegyzés megmarad
    beerkezes.nem_szukseges_beallit(nyt, "Teszt Admin", "Ü-0004", sz[1]["Személy-azonosító"], False)
    assert ir.NEM_SZUKSEGES not in str(_lap(nyt, "Személyek", "Személy-azonosító",
                                            sz[1]["Személy-azonosító"])["Megjegyzés"] or "")


# ---------------------------------------------------------------------- felület
@pytest.fixture
def kornyezet(tmp_path, nyt, monkeypatch):
    (tmp_path / "02_CLIENTS").mkdir()
    (tmp_path / "levelek").mkdir()
    f = tmp_path / "beallitasok.json"
    f.write_text(json.dumps({"nyilvantartas": str(nyt), "ugyfelmappak": str(tmp_path / "02_CLIENTS"),
                             "felhasznalo": "Teszt Admin", "levelszovegek": str(tmp_path / "levelek"),
                             "admin_email": "admin@minta.example"}), encoding="utf-8")
    monkeypatch.setenv("ATVILAGITAS_BEALLITASOK", str(f))
    return tmp_path


def _gomb(at, felirat):
    return next(x for x in at.button if x.label == felirat)


def test_felulet(kornyezet):
    mappa = kornyezet / "02_CLIENTS" / "Tölgyfa Minta Kft"
    (mappa / um.ALMAPPA).mkdir(parents=True)
    (mappa / um.ALMAPPA / "beszkennelt adatlap.pdf").write_bytes(b"%PDF alairt")
    at = AppTest.from_file(str(GYOKER / "app.py"), default_timeout=60)
    at.switch_page("oldalak/beerkezett_iratok.py")
    at.run()
    assert not at.exception, at.exception
    valaszto = at.selectbox(key="bi_valaszto")
    assert any(o.startswith("Ü-0004") for o in valaszto.options)  # várja az aláírt adatlapot
    valaszto.select(next(o for o in valaszto.options if o.startswith("Ü-0004"))).run()
    assert not at.exception, at.exception
    assert any("A lista szerint hiányzik" in w.value for w in at.warning)

    # a mappában lévő fájl besorolása aláírt adatlapként
    at.selectbox(key="bi_b_Ü-0004_0_tipus").select(ir.ALAIRT).run()
    _gomb(at, "Besorolás").click().run()
    assert not at.exception, at.exception
    assert list((mappa / "Szerződés").glob("*_Ü-0004_aláírt_keretszerződés_adatlap.pdf"))

    # Régi Teszt Lajos: nem szükséges; Kovács Minta Bence okmánya hiányzik → hiányos, emlékeztető
    regi = next(c for c in at.checkbox if "Régi Teszt Lajos" in c.label)
    regi.check().run()
    at.button(key="bi_nsz_ment_Ü-0004").click().run()
    assert not at.exception, at.exception
    assert at.radio(key="bi_hiany_Ü-0004").value == "nem"
    assert f"Kovács Minta Bence {ir.OKMANYMASOLAT}" in at.text_area(key="bi_szoveg_Ü-0004").value
    _gomb(at, "Elküldtem – rögzítés a nyilvántartásban").click().run()
    assert not at.exception, at.exception

    # döntés: eltérés a TTNY-től, adatlap szerinti tulajdonossal
    at.checkbox(key="bi_ell_Ü-0004").check()
    at.selectbox(key="bi_elteres_Ü-0004").select("eltérés").run()
    assert _gomb(at, "Rögzítés a nyilvántartásban").disabled  # az adatlap szerinti tulajdonos még üres
    at.text_input(key="bi_adatlap_tt_Ü-0004").input("Kovács Minta Bence (100%)").run()
    _gomb(at, "Rögzítés a nyilvántartásban").click().run()
    assert not at.exception, at.exception
    u = _lap(kornyezet / "nyt.xlsx", "Ügyfelek", "Ügyfél-azonosító", "Ü-0004")
    assert u["Eltérés a TTNY-től (Admin jelöli)"] == "eltérés"
    assert u["Tényleges tulajdonos(ok) az adatlap szerint (ha eltér)"] == "Kovács Minta Bence (100%)"
    assert u["Aláírt adatlap visszaérkezett"] is None  # hiányos: nem került be
    assert "hiánypótlási emlékeztető kiküldve" in u["Megjegyzés"]
