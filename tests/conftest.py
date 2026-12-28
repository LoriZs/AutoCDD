"""Közös tesztbeállítás.

- A tesztek nem írhatnak a program valódi levélszöveg-mappájába.
- A „mai nap” rögzített (MAI_NAP), hogy a határidőktől függő elvárt eredmények
  ne változzanak a naptárral. A program a mai dátumot az `atvilagitas.naptar.ma()`
  függvénytől kérdezi; a tesztek ezt cserélik le.
"""
from datetime import date

import pytest

from atvilagitas import beallitasok, levelek, naptar

MAI_NAP = date(2026, 12, 15)


@pytest.fixture(autouse=True)
def _level_mappa(tmp_path, monkeypatch):
    monkeypatch.setattr(levelek, "LEVEL_MAPPA", tmp_path / "levelek_alap")
    monkeypatch.setattr(beallitasok, "LEVEL_MAPPA", tmp_path / "levelek_alap")


@pytest.fixture(autouse=True)
def _mai_nap(monkeypatch):
    monkeypatch.setattr(naptar, "ma", lambda: MAI_NAP)
