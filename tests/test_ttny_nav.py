"""A TTNY-kinyerő a valódi NAV-elrendezést követő (szintetikus) PDF-en.

Lásd: tests/nav_elrendezes.py – nem félkövér címkék, két rácsváltozat,
többsoros címkék és értékek, szóközös dátumok, „f)” jelleg, háromjegyű országkód.
"""
from datetime import date, datetime

import pytest

from atvilagitas.kinyeres.ttny import kinyer_ttny
from meres.kinyeres_pontossag import osszevet_ttny

from .nav_elrendezes import BETU, elvart, nav_ttny_pdf

pytestmark = pytest.mark.skipif(not BETU.exists(), reason="a teszthez Arial betűtípus kell (Windows)")


@pytest.mark.parametrize("valtozat", ["A", "B"])
def test_nav_elrendezes_minden_mezo(tmp_path, valtozat):
    pdf = tmp_path / f"nav_{valtozat}.pdf"
    a = nav_ttny_pdf(pdf, valtozat)
    eredmeny = osszevet_ttny(kinyer_ttny(pdf), elvart(a))
    hibak = [o for o in eredmeny if not o.helyes]
    assert not hibak, "\n".join(f"{o.mezo}: elvárt „{o.elvart}”, kinyert „{o.kinyert}”" for o in hibak)


@pytest.mark.parametrize("valtozat", ["A", "B"])
def test_nav_elrendezes_figyelmeztetes_nelkul(tmp_path, valtozat):
    pdf = tmp_path / f"nav_{valtozat}.pdf"
    nav_ttny_pdf(pdf, valtozat)
    assert kinyer_ttny(pdf).figyelmeztetesek == []


def test_nav_datumok_es_jelleg(tmp_path):
    pdf = tmp_path / "nav_A.pdf"
    nav_ttny_pdf(pdf, "A")
    a = kinyer_ttny(pdf)
    assert a.idopont.idopont() == datetime(2024, 11, 4, 11, 25, 31)
    assert a.rogzites_datuma.datum() == date(2024, 5, 6)
    assert [t.jelleg_betujel for t in a.tulajdonosok] == ["a", "f"]
    assert [t.mertek_szazalek for t in a.tulajdonosok] == [60.5, 0.0]
