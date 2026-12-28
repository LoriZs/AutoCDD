"""A Streamlit-oldalak betöltődnek-e hiba nélkül (a Streamlit beépített tesztelőjével)."""
import json
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

GYOKER = Path(__file__).resolve().parent.parent
MINTA = GYOKER / "tesztadatok" / "20261217_Nyilvántartás_v7.xlsx"


@pytest.fixture
def beallitasok(tmp_path, monkeypatch):
    def keszit(**kw):
        f = tmp_path / "beallitasok.json"
        f.write_text(json.dumps(kw), encoding="utf-8")
        monkeypatch.setenv("ATVILAGITAS_BEALLITASOK", str(f))
    return keszit


def _futtat(fajl="app.py"):
    return AppTest.from_file(str(GYOKER / fajl), default_timeout=60).run()


def test_teendok_oldal_mintaadatokkal(tmp_path, beallitasok):
    shutil.copy(MINTA, tmp_path / "nyt.xlsx")
    beallitasok(nyilvantartas=str(tmp_path / "nyt.xlsx"), felhasznalo="Teszt Admin")
    at = _futtat()
    assert not at.exception
    assert at.title[0].value == "Teendők"
    assert [m.label for m in at.metric][:2] == ["Aktív ügyfelek", "Teendővel érintett ügyfelek"]
    assert at.metric[0].value == "6"
    assert len(at.table) == 1  # csak olvasható, sortörő táblázat


def test_beallitas_nelkul_a_beallitasokra_iranyit(beallitasok):
    beallitasok()
    at = _futtat()
    assert not at.exception
    assert "Először adja meg a beállításokat" in at.info[0].value


def test_beallitasok_oldal_ervenytelen_ut(tmp_path, beallitasok):
    beallitasok()
    at = _futtat("oldalak/beallitasok.py")
    at.text_input[0].input(str(tmp_path / "nincs.xlsx"))
    at.text_input[2].input("Teszt Admin")
    at.button[0].click().run()
    assert not at.exception
    assert at.error[0].value == "A megadott fájl nem található."
