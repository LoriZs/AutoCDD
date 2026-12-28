"""A PDF típusának felismerése és a forráshely kiemelése az ellenőrző nézethez (PyMuPDF).

A kiemelés csak a memóriában készülő képre kerül, a PDF-fájl nem változik.
"""
from __future__ import annotations

import pymupdf

from .kinyeres.modellek import Teglalap

CEGKIVONAT, TTNY = "cégkivonat", "TTNY"
KIEMELES_SZINE = (0.96, 0.69, 0.0)     # vastag sárga (borostyán) keret
KIEMELES_KITOLTES = (1.0, 0.86, 0.1)   # sárga kitöltés, áttetszően
KIEMELES_VASTAGSAG = 3.0
KORNYEZET = (-40, -28, 40, 28)         # a nagyított kivágás a mező körül (pont): balra, fel, jobbra, le


def tipus_felismerese(pdf: bytes) -> str | None:
    """„cégkivonat”, „TTNY” vagy None az első oldal szövege alapján."""
    try:
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            szoveg = doc[0].get_text() if doc.page_count else ""
    except Exception:
        return None
    if "cégjegyzékszámú" in szoveg or "Cégkivonat" in szoveg:
        return CEGKIVONAT
    if "Tényleges tulajdonosi" in szoveg:
        return TTNY
    return None


def oldalszam(pdf: bytes) -> int:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return doc.page_count


def _kiemel(lap, kiemeles: Teglalap) -> pymupdf.Rect:
    r = pymupdf.Rect(kiemeles) + (-3, -3, 3, 3)
    lap.draw_rect(r, color=KIEMELES_SZINE, fill=KIEMELES_KITOLTES, fill_opacity=0.35, width=KIEMELES_VASTAGSAG,
                  overlay=True)
    return r


def oldalkep(pdf: bytes, oldal: int, kiemeles: Teglalap | None = None, nagyitas: float = 1.6) -> bytes:
    """Az oldal (1-től számozva) PNG-képe; ha van ``kiemeles``, a téglalap vastag sárga kiemeléssel."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        lap = doc[max(1, min(oldal, doc.page_count)) - 1]
        if kiemeles and any(kiemeles):
            _kiemel(lap, kiemeles)
        return lap.get_pixmap(matrix=pymupdf.Matrix(nagyitas, nagyitas)).tobytes("png")


def kivagas(pdf: bytes, oldal: int, kiemeles: Teglalap, nagyitas: float = 3.0) -> bytes:
    """A kiemelt mező környéke nagyítva (PNG), vastag sárga kiemeléssel – az ellenőrző nézet fő képe."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        lap = doc[max(1, min(oldal, doc.page_count)) - 1]
        r = _kiemel(lap, kiemeles)
        kivag = (r + KORNYEZET) & lap.rect
        return lap.get_pixmap(matrix=pymupdf.Matrix(nagyitas, nagyitas), clip=kivag).tobytes("png")
