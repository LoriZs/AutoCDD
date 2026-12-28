"""A cégkivonat-kinyerő tesztjei a szintetikus minta-PDF-eken."""
from datetime import date, datetime

import pymupdf
import pytest

from atvilagitas.kinyeres.cegkivonat import kinyer_cegkivonat
from atvilagitas.kinyeres.modellek import Mezo
from meres.elvart import cegkivonat_cegek, cegkivonat_pdf, elvart_cegkivonat, mintaadat
from meres.kinyeres_pontossag import osszevet


@pytest.mark.parametrize("ceg", cegkivonat_cegek())
def test_minden_mezo_helyes(ceg):
    eredmeny = osszevet(kinyer_cegkivonat(cegkivonat_pdf(ceg)).ertekek(), elvart_cegkivonat(ceg))
    hibak = [o for o in eredmeny if not o.helyes]
    assert not hibak, "\n".join(f"{o.mezo}: elvárt „{o.elvart}”, kinyert „{o.kinyert}”" for o in hibak)


@pytest.mark.parametrize("ceg", cegkivonat_cegek())
def test_nincs_figyelmeztetes(ceg):
    assert kinyer_cegkivonat(cegkivonat_pdf(ceg)).figyelmeztetesek == []


@pytest.mark.parametrize("ceg", cegkivonat_cegek())
def test_listak_hossza(ceg):
    ck, c = kinyer_cegkivonat(cegkivonat_pdf(ceg)), mintaadat().CEGEK[ceg]
    assert len(ck.vezetok) == len(c["vezetok"])
    assert len(ck.tagok) == len(c["tagok"])
    assert len(ck.tevekenysegek) == len(c["tevekenyseg"])


def test_hataly_es_keszult():
    ck = kinyer_cegkivonat(cegkivonat_pdf("Ü-0004"))
    assert ck.hatalyos_datum.datum() == date(2026, 10, 5)
    assert ck.keszult.idopont() == datetime(2026, 11, 25, 11, 48, 19)
    assert ck.letesito_okirat_kelte.datum() == date(2016, 5, 9)


def test_ceg_tag_es_termeszetes_szemely_tag():
    """Ü-0002: a tag cég (holding); H-0002: két természetes személy, csak az egyik többségi."""
    tag = kinyer_cegkivonat(cegkivonat_pdf("Ü-0002")).tagok[0]
    assert tag.jogi_szemely and tag.tobbsegi and tag.anyja_neve is None
    tagok = kinyer_cegkivonat(cegkivonat_pdf("H-0002")).tagok
    assert [t.jogi_szemely for t in tagok] == [False, False]
    assert [t.tobbsegi for t in tagok] == [True, False]


def test_fotevekenyseg():
    ck = kinyer_cegkivonat(cegkivonat_pdf("Ü-0001"))
    assert ck.fotevekenyseg.teaor.ertek == "7022 '25"


@pytest.mark.parametrize("ceg", cegkivonat_cegek())
def test_forrashely_az_erteket_jeloli(ceg):
    """A téglalapban a PDF-ben az érték első szava áll (a kiemeléshez)."""
    pdf = cegkivonat_pdf(ceg)
    ck = kinyer_cegkivonat(pdf)
    with pymupdf.open(pdf) as doc:
        for nev, m in ck.mezok().items():
            szoveg = doc[m.oldal - 1].get_textbox(pymupdf.Rect(m.teglalap))
            assert m.ertek.split()[0] in szoveg, f"{nev}: a téglalapban „{szoveg}” áll"


def test_forrashely_cimke_nelkul():
    """A „Címke: érték” soroknál a kiemelés csak az értéket fogja át, a címkét nem."""
    pdf = cegkivonat_pdf("Ü-0001")
    ck = kinyer_cegkivonat(pdf)
    with pymupdf.open(pdf) as doc:
        szoveg = doc[ck.adoszam.oldal - 1].get_textbox(pymupdf.Rect(ck.adoszam.teglalap))
    assert "Adószám" not in szoveg and "99000017-2-43" in szoveg


def test_nem_hatalyos_tetel_kimarad(tmp_path):
    """Lezárt időszakú tétel (pl. korábbi székhely) nem kerülhet a hatályos adatok közé."""
    from atvilagitas.kinyeres import cegkivonat as modul
    from atvilagitas.kinyeres.pdf_alap import Tetel
    assert modul._hatalyos(Tetel("5/1", [], {"Hatályos": "2018/06/11 ..."}))
    assert not modul._hatalyos(Tetel("5/1", [], {"Hatályos": "2018/06/11 - 2021/03/01"}))


def test_magyar_honapnev():
    assert Mezo("2026. március 2.", 1, (0, 0, 0, 0)).datum() == date(2026, 3, 2)
    assert Mezo("2018. 06. 11.", 1, (0, 0, 0, 0)).datum() == date(2018, 6, 11)


def test_rovatbontas_egysoros_szamokkal():
    """Ha a rovatszám és a cím, illetve a tételszám és a tartalom egy sorban áll, a bontás ugyanaz."""
    import re
    from atvilagitas.kinyeres.pdf_alap import Sor, Szakasz, rovatok_bontasa

    def sor(y, szoveg, felkover=False):
        return Sor(1, [Szakasz(szoveg, (40, y, 300, y + 9), felkover)])

    sorok = [sor(10, "I. Cégformától független adatok"),
             sor(30, "13. A vezető tisztségviselő(k) adatai", True),
             sor(45, "13/1. Teszt Gábor (an.: Minta Erzsébet)"),
             sor(57, "Születési ideje: 1975/09/30"),
             sor(69, "Hatályos: 2018/06/11 ...")]
    rovatok, _ = rovatok_bontasa(sorok, re.compile(r"^(I|II)\.\s+Cégformától"), re.compile(r"^Készült:"))
    assert [(r.kulcs, r.cim) for r in rovatok] == [("I/13", "A vezető tisztségviselő(k) adatai")]
    t = rovatok[0].tetelek[0]
    assert t.szam == "13/1"
    assert [s.szoveg for s in t.sorok] == ["Teszt Gábor (an.: Minta Erzsébet)", "Születési ideje: 1975/09/30"]
    assert t.meta == {"Hatályos": "2018/06/11 ..."}
