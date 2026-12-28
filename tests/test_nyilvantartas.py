"""A nyilvántartás-kezelő és az adatátvétel tesztje a v7 munkafüzet másolatán (szintetikus adatok)."""
import os
import shutil
import warnings
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pytest

from atvilagitas import ellenorzes
from atvilagitas.kinyeres.cegkivonat import kinyer_cegkivonat
from atvilagitas.kinyeres.ttny import kinyer_ttny
from atvilagitas.nyilvantartas.atvetel import atvesz, tulajdonosok_szovege
from atvilagitas.nyilvantartas.excel import (LEGORDULOK, Nyilvantartas, NyilvantartasHiba, legordulok_ellenorzese,
                                             legordulok_szama)
from meres.elvart import cegkivonat_pdf, ttny_pdf

TESZTADATOK = Path(__file__).parent.parent / "tesztadatok"
MINTA = TESZTADATOK / "20261217_Nyilvántartás_v7.xlsx"
# A v4-et az Excel mentette újra, ezért a legördülői x14-bővítményként vannak tárolva (az éles állapot);
# a v7-et nem az Excel mentette, ott a legördülők még egyszerű formában vannak.
EXCELBEN_MENTETT = TESZTADATOK / "20261214_Nyilvántartás_v4.xlsx"
MA = date(2026, 12, 14)
UGYFELEK = ["Ü-0001", "Ü-0002", "Ü-0003", "Ü-0004"]


@pytest.fixture
def nyt(tmp_path):
    ut = tmp_path / "nyilvantartas.xlsx"
    shutil.copy(MINTA, ut)
    return ut


def _wb(ut):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return openpyxl.load_workbook(ut)


def _naplo(ut):
    return [r for r in _wb(ut)["Változásnapló"].iter_rows(min_row=4, values_only=True) if r[0]]


def _kinyer(u):
    return kinyer_cegkivonat(cegkivonat_pdf(u)), kinyer_ttny(ttny_pdf(u))


def _uj_ugyfelle_tesz(ut, u):
    """A meglévő ügyfél azonosító adatait átírja, hogy a program ne találja meg (új ügyfélként kezelje)."""
    wb = _wb(ut)
    ws = wb["Ügyfelek"]
    for r in range(4, 12):
        if ws.cell(r, 1).value == u:
            ws.cell(r, 6).value, ws.cell(r, 7).value = "99-99-000000", "00000000-0-00"
    wb.save(ut)  # az openpyxl itt eldobja a legördülőket – az átvételnek vissza kell állítania


@pytest.mark.parametrize("u", UGYFELEK)
def test_kinyert_adatok_egyeznek_a_nyilvantartassal(nyt, u):
    """A minta-nyilvántartás sorai és a PDF-ekből kinyert adatok egyeznek: csak a beolvasás dátuma és a TTNY-megjegyzés változik."""
    elotte = len(_naplo(nyt))
    e = atvesz(nyt, *_kinyer(u), felhasznalo="Teszt Admin", ma=MA)
    assert (e.ugyfel, e.uj_ugyfel, e.uj_szemelyek) == (u, False, [])
    uj = _naplo(nyt)[elotte:]
    assert {(r[3], r[4]) for r in uj} <= {("Ügyfelek", "Cégkivonat beolvasva"), ("Személyek", "Megjegyzés")}
    assert all(r[1] == "Teszt Admin" and r[2] == u for r in uj)


def test_uj_ugyfel_es_szemelyek(nyt):
    _uj_ugyfelle_tesz(nyt, "Ü-0003")
    regi_szemelyek = [r[0] for r in _wb(nyt)["Személyek"].iter_rows(min_row=4, values_only=True) if r[0]]
    e = atvesz(nyt, *_kinyer("Ü-0003"), felhasznalo="Teszt Admin", ma=MA)
    assert e.uj_ugyfel and e.ugyfel == "Ü-0008"
    assert e.uj_szemelyek == ["SZ-0011"]  # a vezető és a tényleges tulajdonos ugyanaz: egy sor
    with Nyilvantartas.megnyit(nyt, "x") as ny:
        assert ny.ugyfel_ertek("Ü-0008", "Ügyfél típusa") == "jogi személy"
        assert ny.ugyfel_ertek("Ü-0008", "Cégforma") == "Kft."
        assert ny.ugyfel_ertek("Ü-0008", "Tényleges tulajdonos(ok) a TTNY szerint (név, arány)") == "Marko Primjer (100%)"
        assert ny.ugyfel_ertek("Ü-0008", "Cégkivonat hatálya") == datetime(2026, 1, 5)
        assert ny.ugyfel_ertek("Ü-0008", "Eltérés a TTNY-től (Admin jelöli)") is None  # az Admin tölti
        (_, sz), = ny.szemelyek("Ü-0008")
    assert sz["Szerep"] == "ügyvezető; tényleges tulajdonos"
    assert sz["Adatforrás"] == "cégkivonat, TTNY"
    assert (sz["Érdekeltség jellege (Pmt. 3. § 38.)"], sz["Érdekeltség mértéke (%)"], sz["Állampolgárság"]) == \
        ("a)", 100, "szerb")
    assert "Pmt. 9. § (5)–(6)" in sz["Megjegyzés"]
    # a Személyek lap sorrendje nem változott, az új személy a végére került
    uj_sorrend = [r[0] for r in _wb(nyt)["Személyek"].iter_rows(min_row=4, values_only=True) if r[0]]
    assert uj_sorrend == regi_szemelyek + ["SZ-0011"]


def test_legordulok_visszaallnak(tmp_path):
    nyt = tmp_path / "excelben_mentett.xlsx"
    shutil.copy(EXCELBEN_MENTETT, nyt)
    _uj_ugyfelle_tesz(nyt, "Ü-0003")
    assert legordulok_szama(nyt) == 0  # az openpyxl-mentés eldobta őket
    atvesz(nyt, *_kinyer("Ü-0003"), felhasznalo="Teszt Admin", ma=MA)
    assert legordulok_szama(nyt) == len(LEGORDULOK) == 10
    assert legordulok_ellenorzese(nyt) == []


def test_oszlopbeszuras_utan_is_jo_oszlopba_ir(nyt):
    wb = _wb(nyt)
    ws = wb["Ügyfelek"]
    ws.insert_cols(9)  # új oszlop a Székhely után
    ws.cell(3, 9).value = "Új, később beszúrt oszlop"
    wb.save(nyt)
    _uj_ugyfelle_tesz(nyt, "Ü-0001")
    e = atvesz(nyt, *_kinyer("Ü-0001"), felhasznalo="Teszt Admin", ma=MA)
    with Nyilvantartas.megnyit(nyt, "x") as ny:
        assert ny.ugyfel_ertek(e.ugyfel, "Székhely") == "1111 Budapest, Mintakert utca 1."
        assert ny.ugyfel_ertek(e.ugyfel, "Új, később beszúrt oszlop") is None
        assert ny.oszlop("Ügyfelek", "Telephely(ek)") == 10
    assert legordulok_ellenorzese(nyt) == []


def test_zarolt_munkafuzetbe_nem_ir(nyt):
    (nyt.parent / f"~${nyt.name}").write_text("")
    with pytest.raises(NyilvantartasHiba, match="nyitva van"):
        atvesz(nyt, *_kinyer("Ü-0001"), felhasznalo="Teszt Admin", ma=MA)


def test_kozben_modositott_munkafuzetet_nem_irja_felul(nyt):
    with Nyilvantartas.megnyit(nyt, "Teszt Admin") as ny:
        ny.ugyfel_beallit("Ü-0001", {"Telephely(ek)": "1111 Budapest, Minta u. 2."}, "cégkivonat")
        st = nyt.stat()
        os.utime(nyt, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))  # valaki más mentette
        with pytest.raises(NyilvantartasHiba, match="módosította"):
            ny.mentes()


def test_mentes_es_valtozasnaplo(nyt):
    with Nyilvantartas.megnyit(nyt, "Teszt Admin") as ny:
        ny.ugyfel_beallit("Ü-0001", {"Telephely(ek)": "1111 Budapest, Minta u. 2."}, "cégkivonat")
        mentes = ny.mentes(datetime(2026, 12, 14, 9, 30))
    assert mentes.exists() and mentes.parent.name == "Mentések"
    assert _wb(mentes)["Ügyfelek"]["I4"].value is None  # a mentés a módosítás előtti állapot
    utolso = _naplo(nyt)[-1]
    assert utolso[1:] == ("Teszt Admin", "Ü-0001", "Ügyfelek", "Telephely(ek)", None, "1111 Budapest, Minta u. 2.",
                          "cégkivonat")


def test_fajlkor():
    ck, _ = _kinyer("Ü-0001")  # készült: 2025. 12. 15.
    assert ellenorzes.fajlkor(ck, date(2025, 12, 15)) is None
    assert "korábbi, mint az átvilágítás kezdete" in ellenorzes.fajlkor(ck, date(2025, 12, 16))


def test_azonossag():
    ck1, tt1 = _kinyer("Ü-0001")
    _, tt2 = _kinyer("Ü-0002")
    assert ellenorzes.azonossag(ck1, tt1) == []
    figy = ellenorzes.azonossag(ck1, tt2)
    assert len(figy) == 2 and "két különböző cég" in figy[0]


def test_tulajdonosok_szovege_tizedesvesszovel(tmp_path):
    from .nav_elrendezes import nav_ttny_pdf
    pdf = tmp_path / "nav.pdf"
    nav_ttny_pdf(pdf, "A")
    assert tulajdonosok_szovege(kinyer_ttny(pdf)) == "Minta Péter Pál (60,5%); Teszt Anna (0%)"
