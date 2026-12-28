"""Lapozás és szűrés (Teendők, Nyilvántartás), a közszereplői nyilatkozat rögzítése, a Súgó."""
import json
import shutil
import warnings
from pathlib import Path

import openpyxl
import pytest
from streamlit.testing.v1 import AppTest

from atvilagitas import hataridok
from atvilagitas.nyilvantartas import beerkezes
from oldalak import sugo
from atvilagitas import naptar

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
TOBB = 25  # ennyi kitalált ügyfél kerül a minta mellé (7 + 25 = 32 ügyfél)


def _bovit(ut: Path) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(ut)
    ws = wb["Ügyfelek"]
    nev = next(c.column for c in ws[3] if c.value == "Név / cégnév")
    sor = next(r for r in range(4, ws.max_row + 2) if not ws.cell(r, 1).value)
    for i in range(TOBB):
        ws.cell(sor + i, 1).value = f"Ü-{1001 + i}"
        ws.cell(sor + i, nev).value = f"Lapozó Minta {i + 1} Kft."
    wb.save(ut)


@pytest.fixture
def kornyezet(tmp_path, monkeypatch):
    ut = tmp_path / "nyt.xlsx"
    shutil.copy(MINTA, ut)
    f = tmp_path / "beallitasok.json"
    f.write_text(json.dumps({"nyilvantartas": str(ut), "felhasznalo": "Teszt Admin"}), encoding="utf-8")
    monkeypatch.setenv("ATVILAGITAS_BEALLITASOK", str(f))
    return ut


def _app(oldal: str) -> AppTest:
    at = AppTest.from_file(str(GYOKER / "app.py"), default_timeout=60)
    at.switch_page(oldal)
    at.run()
    assert not at.exception, at.exception
    return at


def _gomb(at, felirat):
    return next(b for b in at.button if b.label == felirat)


def test_teendok_sorrend(kornyezet):
    at = _app("oldalak/teendok.py")
    ids = list(at.table[-1].value["Ügyfél-azonosító"])
    assert ids == ["Ü-0004", "Ü-0006", "Ü-0007", "Ü-0001", "Ü-0002"]  # piros, majd sárga
    assert any("1–5. tétel, összesen 5" in c.value for c in at.caption)


def test_teendok_lapozas(kornyezet):
    _bovit(kornyezet)
    at = _app("oldalak/teendok.py")
    assert len(at.table[-1].value) == 20
    _gomb(at, "Következő ›").click().run()
    df = at.table[-1].value
    assert len(df) == 30 - 20 and list(df["Ügyfél-azonosító"])[-2:] == ["Ü-0001", "Ü-0002"]  # a sárga sorok a végén
    assert _gomb(at, "Következő ›").disabled
    at.selectbox(key="te_lap_meret").select(10).run()
    assert len(at.table[-1].value) == 10 and _gomb(at, "‹ Előző").disabled  # méretváltáskor az első oldal


def test_nyilvantartas_szures_es_lapozas(kornyezet):
    _bovit(kornyezet)
    at = _app("oldalak/nyilvantartas.py")
    assert len(at.dataframe[0].value) == 20
    assert any("Nyilvántartás megnyitása Excelben" == b.label for b in at.button)
    _gomb(at, "Következő ›").click().run()
    assert len(at.dataframe[0].value) == 7 + TOBB - 20
    szint = next(m for m in at.multiselect if m.label == "Kockázati szint")
    szint.select("magas").run()
    assert list(at.dataframe[0].value["Azonosító"]) == ["Ü-0003"]  # szűréskor az első oldalra ugrik
    szint.unselect("magas").select("nincs besorolva").run()
    assert len(at.dataframe[0].value) == 20  # Ü-0004 és a 25 új ügyfél
    next(m for m in at.multiselect if m.label == "Kockázati szint").unselect("nincs besorolva").run()
    next(m for m in at.multiselect if m.label == "Állapot").select("Rendben").run()
    assert sorted(at.dataframe[0].value["Azonosító"]) == ["Ü-0003", "Ü-0005"]


def test_kozszereplo_rogzitese(kornyezet):
    szemelyek = [s for s in hataridok.beolvas(kornyezet)["Személyek"] if s.get("Ügyfél-azonosító") == "Ü-0004"]
    allapot = {a.azonosito: a for a in hataridok.szamol(hataridok.beolvas(kornyezet), naptar.ma())}["Ü-0004"]
    assert hataridok.KOZSZEREPLO in [t.szoveg for t in allapot.teendok]
    beerkezes.kozszereplo_beallit(kornyezet, "Teszt Admin", "Ü-0004",
                                  {s["Személy-azonosító"]: "nem" for s in szemelyek})
    adatok = hataridok.beolvas(kornyezet)
    assert {s.get(beerkezes.KOZSZEREPLO) for s in adatok["Személyek"] if s.get("Ügyfél-azonosító") == "Ü-0004"} \
        == {"nem"}
    allapot = {a.azonosito: a for a in hataridok.szamol(adatok, naptar.ma())}["Ü-0004"]
    assert hataridok.KOZSZEREPLO not in [t.szoveg for t in allapot.teendok]
    with pytest.raises(ValueError):
        beerkezes.kozszereplo_beallit(kornyezet, "Teszt Admin", "Ü-0004", {"SZ-x": "talán"})


def test_kozszereplo_a_beerkezett_iratoknal(kornyezet, tmp_path, monkeypatch):
    f = tmp_path / "beallitasok.json"
    f.write_text(json.dumps({"nyilvantartas": str(kornyezet), "felhasznalo": "Teszt Admin",
                             "ugyfelmappak": str(tmp_path)}), encoding="utf-8")
    at = _app("oldalak/beerkezett_iratok.py")
    at.selectbox(key="bi_valaszto").select(next(o for o in at.selectbox(key="bi_valaszto").options
                                                 if o.startswith("Ü-0004"))).run()
    assert not at.exception, at.exception
    assert any(e.label == "Kinek nem kell okmánymásolat?" for e in at.expander)
    radiok = [r for r in at.radio if r.key.startswith("bi_ksz_Ü-0004")]
    assert len(radiok) == 2 and all(r.value is None for r in radiok)
    for r in radiok:
        r.set_value("nem")
    at.run()
    _gomb_ksz = next(b for b in at.button if b.key == "bi_ksz_ment_Ü-0004")
    _gomb_ksz.click().run()
    assert not at.exception, at.exception
    assert {s.get(beerkezes.KOZSZEREPLO) for s in hataridok.beolvas(kornyezet)["Személyek"]
            if s.get("Ügyfél-azonosító") == "Ü-0004"} == {"nem"}


def test_sugo(kornyezet):
    reszek = dict(sugo.reszek(sugo.SUGO.read_text(encoding="utf-8")))
    oldalak = ["Teendők", "Új átvilágítás", "Kommunikáció", "Beérkezett iratok", "Kockázati besorolás",
               "Nyilvántartás", "Beállítások"]
    assert all(o in reszek and reszek[o] for o in oldalak)  # minden képernyőnek van része
    at = _app("oldalak/sugo.py")
    assert [e.label for e in at.expander][:2] == ["Röviden a programról", "Az átvilágítás menete"]
    at.text_input[0].input("eltérésjelzés").run()
    assert 0 < len(at.expander) < len(reszek)
    # minden képernyőn ott a hivatkozás a Súgóra (a fejlécben, a cím mellett)
    assert "_sugo.hivatkozas(" in (GYOKER / "oldalak" / "_megjelenes.py").read_text(encoding="utf-8")
    for o in ("teendok", "nyilvantartas", "kommunikacio", "beerkezett_iratok", "kockazati_besorolas",
              "uj_atvilagitas", "beallitasok"):
        forras = (GYOKER / "oldalak" / f"{o}.py").read_text(encoding="utf-8")
        assert "_megjelenes.fejlec(" in forras and "sugo_resz=False" not in forras, o
