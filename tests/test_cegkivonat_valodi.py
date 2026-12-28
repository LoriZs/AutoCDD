"""A cégkivonat-kinyerő a valódi e-cegjegyzek.hu elrendezést követő (szintetikus) PDF-en.

Lásd: tests/cegkivonat_valodi_elrendezes.py.
"""
from datetime import date

import pytest

from atvilagitas.kinyeres.cegkivonat import ZAJ, kinyer_cegkivonat
from atvilagitas.kinyeres.pdf_alap import sorok_beolvasasa

from .cegkivonat_valodi_elrendezes import BETU, BETU_EKEZET, valodi_cegkivonat_pdf

pytestmark = pytest.mark.skipif(not (BETU.exists() and BETU_EKEZET.exists()),
                                reason="a teszthez Arial és Times New Roman betűtípus kell (Windows)")


@pytest.fixture(scope="module")
def pdf(tmp_path_factory):
    ut = tmp_path_factory.mktemp("ck") / "valodi_elrendezes.pdf"
    return ut, valodi_cegkivonat_pdf(ut)


def test_hatalyos_datum_normal_betus_bevezetobol(pdf):
    ut, a = pdf
    ck = kinyer_cegkivonat(ut)
    assert ck.hatalyos_datum.ertek == a["hataly"]
    assert ck.hatalyos_datum.datum() == date(2026, 8, 12)
    assert not any("bevezető" in f for f in ck.figyelmeztetesek)
    assert not any("eltér" in f for f in ck.figyelmeztetesek), ck.figyelmeztetesek


def test_kulon_sorban_allo_ertekek(pdf):
    ut, a = pdf
    ck = kinyer_cegkivonat(ut)
    assert ck.cegjegyzekszam.ertek == a["cgj"]
    assert ck.cegforma.ertek == a["cegforma"]
    assert ck.bejegyzes_datuma.ertek == a["bejegyezve"]
    assert ck.kezbesitesi_cim.ertek == a["kezbesitesi"]
    assert ck.email.ertek == a["email"]


def test_kulon_szovegdarabban_allo_ekezetek(pdf):
    ut, a = pdf
    ck = kinyer_cegkivonat(ut)
    assert ck.nev.ertek == a["nev"]
    v = ck.vezetok[0]
    assert (v.nev.ertek, v.anyja_neve.ertek, v.tisztseg.ertek) == (a["vezeto"], a["anyja"], a["tisztseg"])
    assert v.lakcim.ertek == "2600 Vác, Teszt utca 22."
    assert ck.adoszam.ertek == a["adoszam"]


def test_902_rovat_tevekenysegei(pdf):
    ut, a = pdf
    ck = kinyer_cegkivonat(ut)
    assert [(t.teaor.ertek, t.megnevezes.ertek) for t in ck.tevekenysegek] == a["tevekenysegek"]
    assert "Hiányzó rovat: I/9" not in ck.figyelmeztetesek


def test_telephely_es_cegkapu(pdf):
    ut, _ = pdf
    ck = kinyer_cegkivonat(ut)
    assert [t.cim.ertek for t in ck.telephelyek] == ["HU-2600 Vác, Minta köz 6."]
    assert ck.mezok()["telephely[1].cim"].ertek == "HU-2600 Vác, Minta köz 6."
    assert [t.cim.ertek for t in ck.fioktelepek] == ["SK-81101 Bratislava, Vzorová 2."]
    assert not any(x in f for f in ck.figyelmeztetesek for x in ("I – 6.", "I – 7.", "I – 59.")), ck.figyelmeztetesek


def test_fotevekenyseg(pdf):
    ut, a = pdf
    ck = kinyer_cegkivonat(ut)
    assert ck.fotevekenyseg is ck.tevekenysegek[0]
    assert ck.tevekenysegek[0].megnevezes.ertek == a["tevekenysegek"][0][1]  # a jelölés nem kerül a megnevezésbe
    assert "Nincs megjelölt főtevékenység." not in ck.figyelmeztetesek


def test_kultag(pdf):
    ut, _ = pdf
    ck = kinyer_cegkivonat(ut)
    assert [t.nev.ertek for t in ck.tagok][1:] == ["Teszt Kornélia"]
    k = ck.tagok[1]
    assert (k.anyja_neve.ertek, k.szuletesi_ido.ertek, k.cim.ertek) == ("Minta Rózsa", "1990/01/02",
                                                                        "6720 Szeged, Minta tér 3.")
    assert not any("II – 2." in f for f in ck.figyelmeztetesek)


def test_tag_bizalmi_vagyonkezeles(pdf):
    ut, a = pdf
    ck = kinyer_cegkivonat(ut)
    t = ck.tagok[0]
    assert t.nev.ertek == a["tag_nev"] and t.cim.ertek == a["tag_cim"]  # a mondat nem keveredik a névvel/címmel
    assert t.bizalmi_vagyonkezeles.ertek == a["tag_bizalmi"]
    assert t.tobbsegi and t.jogi_szemely and t.bizalmi_vagyonkezelokent
    assert ck.mezok()["tag[1].bizalmi_vagyonkezeles"].ertek == a["tag_bizalmi"]


def test_bongeszo_fejlece_zaj(pdf):
    ut, _ = pdf
    assert not any(s.szoveg.startswith("8/12/26") for s in sorok_beolvasasa(ut, ZAJ))
