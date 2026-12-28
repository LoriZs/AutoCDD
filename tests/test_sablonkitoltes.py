"""A keretszerződés és az adatlap kitöltésének tesztjei (kitalált minta-sablonnal).

A cég valódi szerződésmintája nincs a repositoryban. Ha az ``ATVILAGITAS_VALODI_SABLON``
környezeti változó megadja a helyét, a tesztek azon is lefutnak.
"""
import io
import os
import shutil
import subprocess
from pathlib import Path

import pymupdf
import pytest
from docx import Document

from atvilagitas import ellenorzo_adatok as ea
from atvilagitas import sablonkitoltes as sk
from meres.elvart import cegkivonat_pdf, ttny_pdf

GYOKER = Path(__file__).resolve().parent.parent
MINTA_SABLON = GYOKER / "sablonok" / "minta_keretszerzodes_adatlap.docx"
TANACSADO = {"szekhely": "1000 Budapest, Minta tér 1.", "cegjegyzekszam": "01-09-000000",
             "adoszam": "10000000-2-41", "email": "info@minta.example", "telefon": "+36 1 000 0000"}
SABLONOK = [MINTA_SABLON] + ([Path(os.environ["ATVILAGITAS_VALODI_SABLON"])]
                             if os.environ.get("ATVILAGITAS_VALODI_SABLON") else [])


def _beolvas(ugyfel):
    ck, ttny, _, _ = ea.dokumentumok_beolvasasa([(p.name, p.read_bytes())
                                                 for p in (cegkivonat_pdf(ugyfel), ttny_pdf(ugyfel))])
    return ck, ttny


def _szoveg(docx: bytes) -> str:
    d = Document(io.BytesIO(docx))
    reszek = [p.text for p in d.paragraphs]
    reszek += [c.text for t in d.tables for s in t.rows for c in s.cells]
    reszek += [p.text for s in d.sections for p in s.footer.paragraphs]
    return "\n".join(reszek)


@pytest.mark.parametrize("sablon", SABLONOK, ids=lambda p: "minta" if p == MINTA_SABLON else "valodi")
def test_minden_hely_megvan(sablon):
    assert sk.sablon_keszitese(sablon.read_bytes()).hianyzo_helyek == []


@pytest.mark.parametrize("sablon", SABLONOK, ids=lambda p: "minta" if p == MINTA_SABLON else "valodi")
def test_kitoltes_ket_tulajdonossal(sablon):
    ck, ttny = _beolvas("Ü-0002")
    adat = sk.adatok_osszeallitasa(ck, ttny, TANACSADO)
    docx, hiany, helyek = sk.kitolt(sablon.read_bytes(), adat)
    szoveg = _szoveg(docx)
    assert "{{" not in szoveg and "{%" not in szoveg and helyek == []
    for elvart in ("Napkorong Minta Kereskedelmi Korlátolt Felelősségű Társaság", "13-09-990002", "Teszt Gábor",
                   "Teszt Anna", "(60%)", "(40%)", "1000 Budapest, Minta tér 1.", "Napkorong Minta Kft. /"):
        assert elvart in szoveg, elvart
    # a nyilatkozat tulajdonosonként ismétlődik
    assert "Teszt Gábor (tényleges tulajdonos)" in szoveg and "Teszt Anna (tényleges tulajdonos)" in szoveg
    assert hiany == ["Megbízó kapcsolattartója", "Megbízó kapcsolattartójának e-mail-címe",
                     "Megbízó kapcsolattartójának telefonszáma", "a szerződés hatálybalépésének napja"]
    assert szoveg.count(sk.HIANYZO) == 4


def test_adatok_osszeallitasa():
    ck, ttny = _beolvas("Ü-0003")
    adat = sk.adatok_osszeallitasa(ck, ttny, TANACSADO)
    assert adat["k"] == {"nev": "Marko Primjer", "szuletesi_ido": "1972.07.08.", "anyja_neve": "Ana Uzorak",
                         "lakcim": "SRB-11000 Beograd, Primerna ulica 7."}
    assert adat["m"]["kepviselok"] == "Marko Primjer (ügyvezető)"
    assert adat["tulajdonosok"][0]["szuletes"] == "Beograd, 1972.07.08."
    assert adat["tulajdonosok"][0]["erdekeltseg"].endswith("(100%)")


def test_ttny_nelkul_a_tulajdonosi_helyek_kitoltendok():
    ck, _ = _beolvas("Ü-0001")
    adat = sk.adatok_osszeallitasa(ck, None, {})
    docx, hiany, _ = sk.kitolt(MINTA_SABLON.read_bytes(), adat)
    assert "tényleges tulajdonos neve (1.)" in hiany and "Tanácsadó székhelye" in hiany
    assert sk.HIANYZO in _szoveg(docx)


def test_kulonleges_karakterek_es_hiányzó_helyek():
    ck, ttny = _beolvas("Ü-0001")
    ck.nev.ertek = "Kovács & Társa <Minta> Kft."
    docx, _, _ = sk.kitolt(MINTA_SABLON.read_bytes(), sk.adatok_osszeallitasa(ck, ttny, TANACSADO))
    assert "Kovács & Társa <Minta> Kft." in _szoveg(docx)
    ures = io.BytesIO()
    Document().save(ures)
    assert "m.nev" in sk.sablon_keszitese(ures.getvalue()).hianyzo_helyek


def _van_word() -> bool:
    if os.name != "nt" or not shutil.which("powershell"):
        return False
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "[type]::GetTypeFromProgID('Word.Application') -ne $null"], capture_output=True, text=True)
    return r.stdout.strip() == "True"


@pytest.mark.skipif(not _van_word(), reason="A Word-ellenőrzéshez Microsoft Word kell")
@pytest.mark.parametrize("sablon", SABLONOK, ids=lambda p: "minta" if p == MINTA_SABLON else "valodi")
def test_word_megnyitja(tmp_path, sablon):
    ck, ttny = _beolvas("Ü-0002")
    docx, _, _ = sk.kitolt(sablon.read_bytes(), sk.adatok_osszeallitasa(ck, ttny, TANACSADO))
    (tmp_path / "k.docx").write_bytes(docx)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(GYOKER / "tests" / "eszkozok" / "word_pdf.ps1"), str(tmp_path / "k.docx"),
                    str(tmp_path / "k.pdf")], check=True, timeout=180)
    with pymupdf.open(tmp_path / "k.pdf") as d:
        szoveg = "".join(p.get_text() for p in d)
    assert "Teszt Anna" in szoveg and "{{" not in szoveg
