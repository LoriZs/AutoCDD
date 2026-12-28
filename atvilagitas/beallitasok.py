"""Helyi beállítások (fájlhelyek, felhasználónév) a ``beallitasok.json`` fájlban.

A fájl gépenként eltér, ezért nem kerül a Gitbe. A tesztek az
``ATVILAGITAS_BEALLITASOK`` környezeti változóval adhatnak meg más helyet.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

GYOKER = Path(__file__).resolve().parent.parent
MINTA_SABLON = GYOKER / "sablonok" / "minta_keretszerzodes_adatlap.docx"
TENYEZOTABLA = GYOKER / "szabalyzat" / "kockazati_tenyezok.xlsx"
LEVEL_MAPPA = GYOKER / "levelek"


@dataclass
class Beallitasok:
    nyilvantartas: str = ""  # a nyilvántartás (xlsx) teljes útja
    ugyfelmappak: str = ""  # a 02_CLIENTS mappa
    felhasznalo: str = ""  # a Változásnaplóba kerülő név
    sablon: str = ""  # a cég keretszerződés- és adatlapmintája (Word); üres: a kitalált minta-sablon
    tanacsado_szekhely: str = ""
    tanacsado_cegjegyzekszam: str = ""
    tanacsado_adoszam: str = ""
    tanacsado_email: str = ""
    tanacsado_telefon: str = ""
    kockazati_tenyezok: str = ""  # a kockázati tényezők táblázata; üres: szabalyzat/kockazati_tenyezok.xlsx
    kijelolt_vezeto: str = ""  # a kockázati besorolást végző kijelölt vezető (előre kitöltött név)
    admin_email: str = ""  # az Admin e-mail-címe: másolatot (CC) kap a levéltervezetekről
    levelszovegek: str = ""  # a levélszövegek mappája; üres: levelek

    @property
    def level_mappa(self) -> Path:
        return Path(self.levelszovegek) if self.levelszovegek else LEVEL_MAPPA

    @property
    def tenyezotabla_utja(self) -> Path:
        return Path(self.kockazati_tenyezok) if self.kockazati_tenyezok else TENYEZOTABLA

    @property
    def tanacsado(self) -> dict[str, str]:
        """A Tanácsadó (a saját cég) adatai a sablonkitöltéshez."""
        return {k: getattr(self, f"tanacsado_{k}") for k in ("szekhely", "cegjegyzekszam", "adoszam", "email",
                                                               "telefon")}

    @property
    def sablon_utja(self) -> Path:
        return Path(self.sablon) if self.sablon else MINTA_SABLON

    @property
    def minta_sablon(self) -> bool:
        return not self.sablon

    @property
    def hianyzik(self) -> list[str]:
        ki = []
        if not self.nyilvantartas or not Path(self.nyilvantartas).is_file():
            ki.append("a nyilvántartás helye")
        if not self.felhasznalo.strip():
            ki.append("a felhasználó neve")
        return ki


def fajl() -> Path:
    return Path(os.environ.get("ATVILAGITAS_BEALLITASOK", GYOKER / "beallitasok.json"))


def betolt() -> Beallitasok:
    try:
        adat = json.loads(fajl().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return Beallitasok()
    return Beallitasok(**{k: v for k, v in adat.items() if k in Beallitasok.__dataclass_fields__})


def ment(b: Beallitasok) -> None:
    fajl().write_text(json.dumps(asdict(b), ensure_ascii=False, indent=2), encoding="utf-8")
