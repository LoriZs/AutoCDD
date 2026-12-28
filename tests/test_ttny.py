"""A TTNY-kinyerő tesztjei a szintetikus minta-PDF-eken."""
from datetime import date, datetime

import pymupdf
import pytest

from atvilagitas.kinyeres.ttny import kinyer_ttny
from meres.elvart import elvart_ttny, mintaadat, ttny_pdf, ttny_ugyfelek
from meres.kinyeres_pontossag import osszevet_ttny


@pytest.mark.parametrize("ugyfel", ttny_ugyfelek())
def test_minden_mezo_helyes(ugyfel):
    eredmeny = osszevet_ttny(kinyer_ttny(ttny_pdf(ugyfel)), elvart_ttny(ugyfel))
    hibak = [o for o in eredmeny if not o.helyes]
    assert not hibak, "\n".join(f"{o.mezo}: elvárt „{o.elvart}”, kinyert „{o.kinyert}”" for o in hibak)


@pytest.mark.parametrize("ugyfel", ttny_ugyfelek())
def test_nincs_figyelmeztetes(ugyfel):
    assert kinyer_ttny(ttny_pdf(ugyfel)).figyelmeztetesek == []


@pytest.mark.parametrize("ugyfel", ttny_ugyfelek())
def test_tulajdonosok_szama(ugyfel):
    assert len(kinyer_ttny(ttny_pdf(ugyfel)).tulajdonosok) == len(mintaadat().TTNY[ugyfel]["to"])


def test_oldalhataron_atnyulo_tulajdonosok():
    """Ü-0002: a második tényleges tulajdonos a 2. oldalon van."""
    a = kinyer_ttny(ttny_pdf("Ü-0002"))
    assert [t.viselt_nev.oldal for t in a.tulajdonosok] == [1, 2]
    assert [t.mertek_szazalek for t in a.tulajdonosok] == [60.0, 40.0]
    assert a.tulajdonosok[1].szuletesi_nev.ertek == "Próba Anna"


def test_datumok_es_jelleg():
    a = kinyer_ttny(ttny_pdf("Ü-0001"))
    assert a.idopont.idopont() == datetime(2025, 12, 15, 9, 20, 5)
    assert a.rogzites_datuma.datum() == date(2024, 5, 6)
    assert a.tulajdonosok[0].szuletesi_ido.datum() == date(1980, 4, 12)
    assert a.tulajdonosok[0].jelleg_betujel == "a"


@pytest.mark.parametrize("ugyfel", ttny_ugyfelek())
def test_forrashely_a_pdf_szoveget_jeloli(ugyfel):
    """Minden mező téglalapjában a PDF-ben ténylegesen az érték (első szava) áll – ez kell a kiemeléshez."""
    pdf = ttny_pdf(ugyfel)
    a = kinyer_ttny(pdf)
    with pymupdf.open(pdf) as doc:
        for nev, m in a.mezok().items():
            szoveg = doc[m.oldal - 1].get_textbox(pymupdf.Rect(m.teglalap))
            assert m.ertek.split()[0] in szoveg, f"{nev}: a téglalapban „{szoveg}” áll"


def test_zajszoveg_nem_kerul_az_adatok_koze():
    a = kinyer_ttny(ttny_pdf("Ü-0002"))
    for nev, ertek in a.ertekek().items():
        assert "MINTA – kitalált" not in ertek and not ertek.startswith("Oldal:"), nev
