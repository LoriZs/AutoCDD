"""A kockázati besorolás (⑥) tesztjei: tényezőtáblázat, előjelölés, javaslat, rögzítés, felület."""
import json
import shutil
import warnings
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest
from streamlit.testing.v1 import AppTest

from atvilagitas import hataridok
from atvilagitas import kockazat as kz
from atvilagitas import tenyezotabla as tt
from atvilagitas.nyilvantartas import besorolas

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"
MINTA_V5 = GYOKER / "tesztadatok" / "20261214_Nyilvántartás_v5.xlsx"  # a két új oszlop nélkül
MA = date(2026, 12, 14)


@pytest.fixture
def tabla_ut(tmp_path):
    return tt.keszit(tmp_path / "kockazati_tenyezok.xlsx")


@pytest.fixture
def nyt(tmp_path):
    ut = tmp_path / "nyt.xlsx"
    shutil.copy(MINTA, ut)
    return ut


def _ugyfel(azon, ut=MINTA):
    adatok = hataridok.beolvas(ut)
    u = next(x for x in adatok["Ügyfelek"] if x.get("Ügyfél-azonosító") == azon)
    return u, [s for s in adatok["Személyek"] if s.get("Ügyfél-azonosító") == azon]


def _javaslat(tabla, azon):
    tenyezok = tabla.ervenyes(MA)
    u, sz = _ugyfel(azon)
    e = kz.elojelol(tenyezok, u, sz)
    return kz.javaslat(tenyezok, set(e.jelolt)), e


def _tenyezo_sor_modositasa(ut, azon, oszlop, ertek):
    wb = openpyxl.load_workbook(ut)
    ws = wb[tt.TENYEZOK_LAP]
    fej = {c.value: c.column for c in ws[1]}
    sor = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value == azon)
    ws.cell(sor, fej[oszlop]).value = ertek
    wb.save(ut)


def _lap_sorai(ut, lap="Kockázati besorolások"):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        wb = openpyxl.load_workbook(ut)
    ws = wb[lap]
    fej = {c.column: c.value for c in ws[3] if c.value}
    return ws, [{h: ws.cell(r, c).value for c, h in fej.items()} for r in range(4, ws.max_row + 1)
                if ws.cell(r, 1).value]


# ---------------------------------------------------------------------- tényezőtáblázat
def test_tablazat_tartalma(tabla_ut):
    t = kz.betolt(tabla_ut)
    assert t.valtozat == "2022.01.01" and t.hatalybalepes == date(2022, 1, 1) and t.felulvizsgalat_honap == 12
    azon = [x.azonosito for x in t.tenyezok]
    assert azon[:7] == [f"A-0{i}" for i in range(1, 8)] and azon[-1] == "M-22" and len(set(azon)) == 25
    inaktiv = {x.azonosito for x in t.tenyezok if not x.aktiv}
    assert inaktiv == {"A-07", "M-19", "M-20", "M-21", "M-22"}
    assert all(x.forras.startswith(tt.NAV) for x in t.tenyezok if x.azonosito in inaktiv)
    assert all(x.forras.startswith("cégszabályzat") for x in t.tenyezok if x.azonosito not in inaktiv)
    assert len(t.ervenyes(MA)) == 20


def test_inaktivalas_es_hatalyossag(tabla_ut):
    assert "M-05" in [x.azonosito for x in kz.betolt(tabla_ut).ervenyes(MA)]
    _tenyezo_sor_modositasa(tabla_ut, "M-05", tt.AKTIV, "nem")
    _tenyezo_sor_modositasa(tabla_ut, "M-08", tt.EDDIG, datetime(2026, 6, 30))
    _tenyezo_sor_modositasa(tabla_ut, "M-19", tt.AKTIV, "igen")
    _tenyezo_sor_modositasa(tabla_ut, "M-19", tt.ETTOL, datetime(2027, 1, 1))
    t = kz.betolt(tabla_ut)  # a módosított fájlt újraolvassa
    ma = [x.azonosito for x in t.ervenyes(MA)]
    assert "M-05" not in ma and "M-08" not in ma and "M-19" not in ma
    assert "M-08" in [x.azonosito for x in t.ervenyes(date(2026, 6, 30))]  # régi besorolás napján még hatályos
    assert "M-19" in [x.azonosito for x in t.ervenyes(date(2027, 1, 1))]
    assert t.tenyezo("M-05") is not None  # a lezárt tényező a táblázatban marad


def test_hibas_tablazat(tabla_ut):
    _tenyezo_sor_modositasa(tabla_ut, "M-02", tt.AZONOSITO, "M-01")
    _tenyezo_sor_modositasa(tabla_ut, "M-03", tt.HATAS, "közepes")
    with pytest.raises(kz.TablaHiba) as e:
        kz.betolt(tabla_ut)
    assert "többször szerepel" in str(e.value) and "a hatás" in str(e.value)
    with pytest.raises(kz.TablaHiba, match="nem található"):
        kz.betolt(tabla_ut.with_name("nincs.xlsx"))


# ---------------------------------------------------------------------- javaslat
def test_u0003_kiemelt_kozszereplo_magas(tabla_ut):
    jav, e = _javaslat(kz.betolt(tabla_ut), "Ü-0003")
    assert jav == kz.MAGAS
    assert set(e.jelolt) == {"M-12", "M-09"}  # kiemelt közszereplő; szerb állampolgár (létesítéskor)
    assert "Marko Primjer" in e.jelolt["M-12"] and "szerb" in e.jelolt["M-09"]
    # felülvizsgálatkor a fennállás alatti M-18 is előjelölt, és a korábbi tényezők is
    u, sz = _ugyfel("Ü-0003")
    felulv = kz.elojelol(kz.betolt(tabla_ut).ervenyes(MA), u, sz, korabbi=["M-04"])
    assert set(felulv.jelolt) == {"M-12", "M-09", "M-18", "M-04"}
    t = kz.betolt(tabla_ut).ervenyes(MA)
    terv = kz.indoklas_tervezet(kz.MAGAS, t, set(e.jelolt), jav)
    assert terv.startswith("Magas kockázati tényező áll fenn") and "M-12" in terv
    assert kz.indoklas_kotelezo(kz.MAGAS, None, jav) and not kz.hianyzo_indoklas(terv)


def test_u0001_atlagos(tabla_ut):
    jav, e = _javaslat(kz.betolt(tabla_ut), "Ü-0001")
    assert jav == kz.ATLAGOS and not e.jelolt
    assert not kz.indoklas_kotelezo(kz.ATLAGOS, None, jav)
    assert kz.indoklas_kotelezo(kz.ATLAGOS, "magas", jav)  # felülvizsgálatkor a változás indoklást kíván


def test_u0005_maganszemely_csak_indokolt_alacsony(tabla_ut):
    t = kz.betolt(tabla_ut).ervenyes(MA)
    jav, e = _javaslat(kz.betolt(tabla_ut), "Ü-0005")
    assert jav == kz.ATLAGOS and not e.jelolt  # alacsony-feltételt a program nem jelöl elő
    u, _ = _ugyfel("Ü-0005")
    assert "Magánszemély" in kz.alacsony_figyelmeztetes(u)
    assert kz.indoklas_kotelezo(kz.ALACSONY, None, jav)
    terv = kz.indoklas_tervezet(kz.ALACSONY, t, set(), jav)
    assert kz.VEZETO_INDOKLASA in terv and kz.hianyzo_indoklas(terv)  # a tervezet önmagában nem elég
    assert not kz.hianyzo_indoklas(terv.replace(kz.VEZETO_INDOKLASA, "Egyedi, alacsony összegű megbízás."))
    # alacsony-feltétel bejelölésével a javaslat alacsony, magas tényezővel együtt magas
    assert kz.javaslat(t, {"A-05"}) == kz.ALACSONY and kz.javaslat(t, {"A-05", "M-17"}) == kz.MAGAS


def test_csoportok_felulvizsgalatkor(tabla_ut):
    t = kz.betolt(tabla_ut).ervenyes(MA)
    elso = kz.csoportok(t, felulvizsgalat=False)
    felulv = kz.csoportok(t, felulvizsgalat=True)
    assert "létesítésekor" in elso[0].cim and "fennállása alatt" in felulv[0].cim
    # felülvizsgálatkor a létesítéskori tényezők (pl. kiemelt közszereplő) is látszanak, külön csoportban
    assert "M-12" in [x.azonosito for x in felulv[1].tenyezok]
    assert sorted(x.azonosito for c in elso for x in c.tenyezok) == sorted(x.azonosito for c in felulv
                                                                           for x in c.tenyezok)


# ---------------------------------------------------------------------- rögzítés
def test_rogzites_v5_megjegyzesbe(tmp_path):
    nyt = tmp_path / "v5.xlsx"
    shutil.copy(MINTA_V5, nyt)
    besorolas.rogzit(nyt, "Teszt Admin", "Ü-0003", datum=MA, szint="magas", indoklas="M-12 kiemelt közszereplő.",
                     besorolta="Teszt Vezető Vera", valtozat="2022.01.01", tenyezok=["M-12", "M-09"])
    ws, sorok = _lap_sorai(nyt)
    uj = sorok[-1]
    assert uj["Ügyfél-azonosító"] == "Ü-0003" and uj["Megállapított kockázati szint"] == "magas"
    assert uj["Besorolta / felülvizsgálta (kijelölt vezető)"] == "Teszt Vezető Vera"
    assert uj["Megjegyzés"] == "Szabályzat-változat: 2022.01.01; Fennálló kockázati tényezők: M-12; M-09"
    # a képletek a munkafüzet szerintiek
    r = len(sorok) + 3
    assert all(ws[f"{b}{r}"].value == k for b, k in besorolas._kepletek(r).items())
    naplo = _lap_sorai(nyt, "Változásnapló")[1]
    assert any(n["Forrás"] == besorolas.FORRAS and n["Ügyfél-azonosító"] == "Ü-0003" for n in naplo)
    # visszaolvasás: változat és tényezők
    b = hataridok.besorolasok(hataridok.beolvas(nyt)["Kockázati besorolások"])["Ü-0003"][-1]
    assert b["valtozat"] == "2022.01.01" and kz.tenyezo_azonositok(b["tenyezok"]) == ["M-12", "M-09"]


def test_rogzites_v6_oszlopokba(nyt):
    besorolas.rogzit(nyt, "Teszt Admin", "Ü-0001", datum=MA, szint="átlagos", indoklas="",
                     besorolta="Teszt Vezető Vera", valtozat="2022.01.01", tenyezok=[], megjegyzes="éves felülvizsgálat")
    uj = _lap_sorai(nyt)[1][-1]
    assert uj[besorolas.VALTOZAT] == "2022.01.01" and uj[besorolas.TENYEZOK] is None
    assert uj["Megjegyzés"] == "éves felülvizsgálat" and uj[next(h for h in uj if h.startswith("Indoklás"))] is None
    besorolas.rogzit(nyt, "Teszt Admin", "Ü-0003", datum=MA, szint="magas", indoklas="M-12.", besorolta="V",
                     valtozat="2022.01.01", tenyezok=["M-12", "M-09"])
    uj = _lap_sorai(nyt)[1][-1]
    assert uj[besorolas.TENYEZOK] == "M-12; M-09" and uj["Megjegyzés"] is None
    b = hataridok.besorolasok(hataridok.beolvas(nyt)["Kockázati besorolások"])["Ü-0003"][-1]
    assert b["valtozat"] == "2022.01.01" and kz.tenyezo_azonositok(b["tenyezok"]) == ["M-12", "M-09"]


def test_elokeszitett_tartomanyon_kivul():
    # az új sor képletei egyeznek a munkafüzet előkészített soraiéval
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        ws = openpyxl.load_workbook(MINTA)["Kockázati besorolások"]
    assert all(ws[f"{b}500"].value == k for b, k in besorolas._kepletek(500).items())


# ---------------------------------------------------------------------- szabályzatváltozás jelzése
def test_regi_szabalyzat_jelzes(nyt):
    adatok = hataridok.beolvas(nyt)
    a = {x.azonosito: x for x in hataridok.szamol(adatok, MA, ("2022.01.01", date(2022, 1, 1)))}
    assert not any(x.regi_szabalyzat for x in a.values())  # minden besorolás a hatálybalépés után
    a = {x.azonosito: x for x in hataridok.szamol(adatok, MA, ("2026.12.01", date(2026, 12, 1)))}
    assert a["Ü-0002"].regi_szabalyzat and not a["Ü-0007"].regi_szabalyzat  # megszűnt: nem jelez
    besorolas.rogzit(nyt, "Teszt Admin", "Ü-0002", datum=MA, szint="átlagos", indoklas="", besorolta="V",
                     valtozat="2026.12.01", tenyezok=[])
    a = {x.azonosito: x for x in hataridok.szamol(hataridok.beolvas(nyt), MA, ("2026.12.01", date(2026, 12, 1)))}
    assert not a["Ü-0002"].regi_szabalyzat and a["Ü-0002"].besorolas_valtozata == "2026.12.01"
    assert not any(t.szoveg.startswith("Szabályzat") for x in a.values() for t in x.teendok)  # nem teendő


# ---------------------------------------------------------------------- felület
@pytest.fixture
def kornyezet(tmp_path, nyt, tabla_ut, monkeypatch):
    f = tmp_path / "beallitasok.json"
    f.write_text(json.dumps({"nyilvantartas": str(nyt), "felhasznalo": "Teszt Admin",
                             "kockazati_tenyezok": str(tabla_ut), "kijelolt_vezeto": "Teszt Vezető Vera"}),
                 encoding="utf-8")
    monkeypatch.setenv("ATVILAGITAS_BEALLITASOK", str(f))
    return tmp_path


def _gomb(at, felirat):
    return next(x for x in at.button if x.label == felirat)


def _valaszt(at, azon):
    v = at.selectbox(key="kb_valaszto")
    v.select(next(o for o in v.options if o.startswith(azon))).run()
    assert not at.exception, at.exception


def test_felulet(kornyezet, nyt):
    at = AppTest.from_file(str(GYOKER / "app.py"), default_timeout=60)
    at.switch_page("oldalak/kockazati_besorolas.py")
    at.run()
    assert not at.exception, at.exception
    at.toggle[0].set_value(False).run()

    # Ü-0003: előjelölt M-12, javaslat magas, rögzítés
    _valaszt(at, "Ü-0003")
    assert at.checkbox(key="kb_t_Ü-0003_M-12").value and at.checkbox(key="kb_t_Ü-0003_M-09").value
    assert any("javaslata: **magas**" in x.value for x in at.error)
    assert at.radio(key="kb_szint_Ü-0003_magas").value == "magas"
    _gomb(at, "Besorolás rögzítése a nyilvántartásban").click().run()
    assert not at.exception, at.exception
    uj = _lap_sorai(nyt)[1][-1]
    assert uj["Ügyfél-azonosító"] == "Ü-0003" and uj["Megállapított kockázati szint"] == "magas"
    assert "M-12" in uj[besorolas.TENYEZOK] and uj["Besorolta / felülvizsgálta (kijelölt vezető)"] == "Teszt Vezető Vera"

    # Ü-0005: javaslat átlagos; alacsony csak kitöltött indoklással rögzíthető
    _valaszt(at, "Ü-0005")
    assert at.radio(key="kb_szint_Ü-0005_átlagos").value == "átlagos"
    at.radio(key="kb_szint_Ü-0005_átlagos").set_value("alacsony").run()
    assert any("Magánszemély" in w.value for w in at.warning)
    assert _gomb(at, "Besorolás rögzítése a nyilvántartásban").disabled
    ind = next(x for x in at.text_area if x.key.startswith("kb_ind_Ü-0005_alacsony"))
    ind.input(ind.value.replace(kz.VEZETO_INDOKLASA, "Egyszeri, alacsony összegű bevallás-készítés.")).run()
    assert not _gomb(at, "Besorolás rögzítése a nyilvántartásban").disabled
    _gomb(at, "Besorolás rögzítése a nyilvántartásban").click().run()
    assert not at.exception, at.exception
    uj = _lap_sorai(nyt)[1][-1]
    assert uj["Ügyfél-azonosító"] == "Ü-0005" and uj["Megállapított kockázati szint"] == "alacsony"
    assert "Egyszeri, alacsony összegű" in uj[next(h for h in uj if h.startswith("Indoklás"))]
