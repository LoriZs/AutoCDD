"""Maszkolt szerkezetleírás egy PDF-ről – a kinyerő valódi PDF-hez igazításához.

Valódi PDF tartalma nem adható tovább a fejlesztéshez. Ez az eszköz helyben egy szöveges
leírást készít a PDF felépítéséről: soronként az oldal, a hely, a betűtípus,
a betűméret, a félkövérség és a szöveg **maszkolva**. Az űrlapok ismert szavai
(SZOKINCS) olvashatók maradnak, minden más szó betűi X-re, számjegyei 9-re
cserélődnek („Teszt Gábor” → „Xxxxx Xxxxx”, „2026.03.20” → „9999.99.99”).

A kimenetet a felhasználó átnézi, mielőtt továbbadja.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pymupdf

from atvilagitas.kinyeres import cegkivonat, ttny
from atvilagitas.kinyeres.modellek import MAGYAR_HONAPOK
from atvilagitas.kinyeres.pdf_alap import META_CIMKEK, felkover_e

# Az űrlapok állandó szövegei (címkék, címek, tájékoztató szöveg) – ezek szavai olvashatók maradnak.
URLAP_SZOVEGEK = [
    *ttny.SOROS_CIMKEK, *ttny.ADATSZOLGALTATO_CIMKEK, *ttny.BEJELENTES_CIMKEK, *ttny.TULAJDONOS_CIMKEK,
    ttny.TULAJDONOS_BLOKK, ttny.ZARO_SZAKASZ, *META_CIMKEK,
    "Tényleges tulajdonosi nyilvántartáshoz kapcsolódó lekérdezés", "Részletes adatok", "BEJELENTETT ADATOK",
    "Nemzeti Adó- és Vámhivatal", "Oldal", "Lekérdezés lekérdezése lekérdező azonosítója időpontja dátuma",
    "Szolgáltatói Szolgáltató Igen Nem nincs adat eredmény találat",
    "Szavazati jog vagy tulajdoni hányad legalább huszonöt százalékával rendelkezik Pmt pont",
    "A szervezet vezető tisztségviselője, bizalmi vagyonkezelési jogviszony esetén a vagyonrendelő, "
    "vagyonkezelő, kedvezményezett vagy a vagyonkezelést ellenőrző nem természetes személy",
    "Az adatbázisban szereplő adatok a számlavezetők adatszolgáltatásából származnak, az adatbázis nem minősül "
    "közhiteles hatósági nyilvántartásnak. Ha az adatok nem pontosak vagy hibásak, vagy a lekérdezés nem jár "
    "eredménnyel, úgy a hatóság és szolgáltató eltérés jelzést tehet, az adatnak a javítását az adatszolgáltató "
    "a számlavezetőnél kezdeményezheti. Mivel a nyilvántartások vezetése során a NAV nem adóhatósági jogkörben "
    "jár el, így adatjavítási tevékenységet sem végez a beérkező adatokkal.",
    # cégkivonat
    "Tárolt Cégkivonat cégjegyzékszámú adószám cég napján hatályos adatai a következők",
    "Cégformától független függő adatok Általános Cégjegyzékszám Cégforma Bejegyezve",
    "A cég elnevezése rövidített székhelye létesítő okirat kelte tevékenysége Főtevékenység jegyzett tőkéje "
    "Megnevezés Összeg Pénznem Pénzbeli hozzájárulás Összesen Ft",
    "A vezető tisztségviselő(k), a képviseletre jogosult(ak) adatai Születési ideje Adóazonosító jel "
    "A képviselet módja önálló együttes A képviseletre jogosult tisztsége ügyvezető",
    "A hiteles cégaláírási nyilatkozat vagy az ügyvéd által ellenjegyzett aláírás-minta benyújtásra került "
    "Jogviszony kezdete",
    "A cég statisztikai számjele adószáma Közösségi adószám Adószám státusza érvényes Státusz kezdete",
    "A cég pénzforgalmi jelzőszáma A számla megnyitásának dátuma A pénzforgalmi jelzőszámot kezeli",
    "A cég elektronikus elérhetősége kézbesítési címe e-mail cégjegyzékszámai Vezetve nyilvántartásában "
    "Törvényszék Cégbírósága Európai Egyedi Azonosító EUID",
    "A tag(ok) adatai A szavazati jog mértéke meghaladja az 50%-ot A tagsági jogviszony kezdete an",
    "Készült A szolgáltatott adatok a kibocsátás időpontjában megegyeznek a cégnyilvántartó rendszer adataival",
    "A Cg", " ".join(MAGYAR_HONAPOK),
    "A cég tagja e jogállását bizalmi vagyonkezelőként szerezte meg",
]
SZO = re.compile(r"\w+", re.UNICODE)
SZOKINCS = {s.lower() for szoveg in URLAP_SZOVEGEK for s in SZO.findall(szoveg) if not s.isdigit()}


def _maszkol_szo(szo: str) -> str:
    if szo.lower() in SZOKINCS:
        return szo
    return "".join("9" if ch.isdigit() else ("X" if ch.isupper() else "x") if ch.isalpha() else ch for ch in szo)


# Az űrlap szerkezetéhez tartozó számok: rovat- és tételszám („13.”, „902.”, „13/1.”) – ezek nem adatok.
SZERKEZETI_SZAM = re.compile(r"^\d{1,4}\.$|^\d{1,4}/\d{1,3}\.$")


def maszkol(szoveg: str) -> str:
    """Az ismeretlen szavakat X-re (számjegyeket 9-re) cseréli; az írásjelek és szóközök maradnak.

    Kivétel: az önálló rovat- és tételszám („13.”, „13/1.”) olvasható marad.
    """
    if SZERKEZETI_SZAM.match(szoveg.strip()):
        return szoveg
    return SZO.sub(lambda m: _maszkol_szo(m.group()), szoveg)


def szerkezet(pdf: Path) -> str:
    """A PDF maszkolt szerkezetleírása szövegként."""
    ki: list[str] = []
    betutipusok: Counter = Counter()
    with pymupdf.open(pdf) as doc:
        ki.append(f"Oldalak száma: {doc.page_count}")
        for i, oldal in enumerate(doc, start=1):
            ki.append(f"\n===== {i}. oldal ({oldal.rect.width:.0f} × {oldal.rect.height:.0f} pt), "
                      f"képek: {len(oldal.get_images())}")
            sorok = 0
            for blokk in oldal.get_text("dict")["blocks"]:
                for sor in blokk.get("lines", []):
                    szakaszok = [s for s in sor["spans"] if s["text"].strip()]
                    if not szakaszok:
                        continue
                    sorok += 1
                    x0, y0 = sor["bbox"][0], sor["bbox"][1]
                    reszek = []
                    for s in szakaszok:
                        b = felkover_e(s)
                        betutipusok[(s["font"], round(s["size"], 1), b, bool(s["flags"] & 16))] += 1
                        reszek.append(("[F] " if b else "") + maszkol(s["text"].strip()))
                    meret = szakaszok[0]["size"]
                    ki.append(f"y={y0:6.1f} x={x0:5.1f} {meret:4.1f}pt | " + " | ".join(reszek))
            if sorok == 0:
                ki.append("(ezen az oldalon nincs kinyerhető szöveg – kép vagy szkennelt oldal?)")
    fej = ["Betűtípusok (név, méret, félkövér a program szerint, félkövér-jelzőbit, előfordulás):"]
    for (nev, meret, b, bit), db in sorted(betutipusok.items(), key=lambda x: -x[1]):
        fej.append(f"  {nev:40} {meret:4.1f}pt  félkövér={'igen' if b else 'nem':4} bit={'igen' if bit else 'nem':4} {db} db")
    jelmagyarazat = ("Jelmagyarázat: [F] = félkövér szakasz; „|” = szakaszhatár egy soron belül; "
                     "X/x = maszkolt betű, 9 = maszkolt számjegy.")
    return "\n".join([jelmagyarazat, *fej, *ki]) + "\n"


def mentes(pdf: Path, cel: Path) -> None:
    cel.write_text(szerkezet(pdf), encoding="utf-8-sig")
