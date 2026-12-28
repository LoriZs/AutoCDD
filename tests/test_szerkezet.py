"""A maszkoló szerkezetfeltáró tesztjei: a kimenetben mintaadat nem maradhat olvasható."""
import re

import pytest

from atvilagitas.kinyeres.pdf_alap import felkover_e
from meres import huzd_ra
from meres.elvart import PDF_MAPPA, mintaadat
from meres.szerkezet import SZERKEZETI_SZAM, SZO, SZOKINCS, maszkol, szerkezet


def _ertekek(x):
    """A mintaadat összes szöveges értéke (rekurzívan)."""
    if isinstance(x, dict):
        for v in x.values():
            yield from _ertekek(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _ertekek(v)
    elif x is not None and not isinstance(x, bool):
        yield str(x)


def _adatszavak():
    d = mintaadat()
    szavak = set()
    for ertek in _ertekek([d.CEGEK, d.TTNY, d.LEKERDEZO]):
        szavak |= {s for s in SZO.findall(ertek) if s.lower() not in SZOKINCS}
    return szavak


def test_maszkolas():
    assert maszkol("Teszt Gábor") == "Xxxxx Xxxxx"
    assert maszkol("2026.03.20 10:15:44") == "9999.99.99 99:99:99"
    assert maszkol("Viselt név") == "Viselt név"
    assert maszkol("Adatszolgáltató címe: 2040 Budaörs") == "Adatszolgáltató címe: 9999 Xxxxxxx"


@pytest.mark.parametrize("pdf", sorted(PDF_MAPPA.glob("*.pdf")), ids=lambda p: p.name)
def test_nincs_olvashato_mintaadat(pdf):
    """A szerkezetleírásban egyetlen mintaadat-szó vagy számjegy sem maradhat olvasható."""
    szoveg = szerkezet(pdf)
    sorok = [s.split(" | ", 1)[1] for s in szoveg.splitlines() if s.startswith("y=")]
    # az önálló rovat- és tételszámok („13.”, „13/1.”) szándékosan olvashatók
    sorok = [s for s in sorok if not SZERKEZETI_SZAM.match(s.removeprefix("[F] ").strip())]
    # a maszk jelei (csupa 9, illetve csupa X/x) nem adatok, akkor sem, ha egy mintaadat véletlenül ilyen
    kimeneti_szavak = {s for sor in sorok for s in SZO.findall(sor) if not re.fullmatch(r"9+|[Xx]+", s)}
    szivargas = kimeneti_szavak & _adatszavak()
    assert not szivargas, f"olvasható maradt: {sorted(szivargas)}"
    assert not any(re.search(r"[0-8]", sor) for sor in sorok), "maszkolatlan számjegy maradt a szövegben"


def test_cimkek_olvashatok():
    szoveg = szerkezet(next(PDF_MAPPA.glob("MINTA_TTNY_U-0001_*.pdf")))
    for cimke in ("Viselt név", "Születési hely", "Adatszolgáltató neve", "Bekérdezés azonosító:"):
        assert cimke in szoveg
    assert "[F] Viselt név" in szoveg  # a félkövérség látszik


def test_felkover_betutipus_nevbol():
    assert felkover_e({"flags": 0, "font": "ABCDEF+Arial-BoldMT"})
    assert felkover_e({"flags": 0, "font": "Helvetica-Bold"})
    assert felkover_e({"flags": 0, "font": "Calibri,Bold"})
    assert felkover_e({"flags": 16, "font": "Arial"})
    assert not felkover_e({"flags": 0, "font": "ArialMT"})
    assert not felkover_e({"flags": 0, "font": "Times-Roman"})


def test_szerkezet_mod_a_pdf_melle_ir(tmp_path):
    import shutil
    pdf = tmp_path / "valami.pdf"
    shutil.copy(next(PDF_MAPPA.glob("MINTA_TTNY_U-0001_*.pdf")), pdf)
    assert huzd_ra.main([str(pdf), "--szerkezet", "--nem-var"]) == 0
    kesz = list(tmp_path.glob("szerkezet_*.txt"))
    assert len(kesz) == 1 and "valami" not in kesz[0].name  # a PDF neve nem kerül a fájlnévbe


def test_rovat_es_tetelszam_olvashato():
    assert maszkol("13.") == "13." and maszkol("902.") == "902." and maszkol("13/1.") == "13/1."
    assert maszkol("13. ügyvezető") != "13. ügyvezető"  # csak az önálló szám marad
    assert maszkol("2018/06/11") == "9999/99/99"
    assert maszkol("A Cg.01-09-990001 cég 2026. március 2. napján hatályos") == \
        "A Cg.99-99-999999 cég 9999. március 9. napján hatályos"
