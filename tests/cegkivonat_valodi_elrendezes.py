"""Szintetikus cégkivonat-PDF a valódi e-cegjegyzek.hu elrendezés szerint – csak kitalált adatokkal.

Az elrendezés egy valódi kivonat maszkolt szerkezetleírásából származik:

* nincs félkövér szöveg (a bevezető mondat és a rovatcímek is normál betűsek);
* az ő és ű betű külön szövegdarabban áll (a valódi PDF Type3 betűtípusai miatt);
* a bevezető mondat darabjai között nincs szóköz karakter, csak rés;
* „Címke:” és az érték két külön szövegsor ugyanabban a magasságban;
* a tevékenységek a 902. rovatban, „9/…” tételszámmal; a TEÁOR-kód és a
  megnevezés külön sor, a megnevezés többsoros lehet;
* böngésző nyomtatási fejléce és lábléce minden oldalon; US Letter oldalméret.
"""
from __future__ import annotations

from pathlib import Path

import pymupdf

BETU = Path("C:/Windows/Fonts/arial.ttf")
BETU_EKEZET = Path("C:/Windows/Fonts/times.ttf")  # az ő/ű külön betűtípussal → külön szövegdarab
KULON = set("őűŐŰ")


class Iro:
    def __init__(self, doc: pymupdf.Document):
        self.doc = doc
        self.f0 = pymupdf.Font(fontfile=str(BETU))
        self.f2 = pymupdf.Font(fontfile=str(BETU_EKEZET))

    def oldal(self, n: int, osszes: int) -> pymupdf.Page:
        o = self.doc.new_page(width=612, height=792)
        o.insert_font(fontname="F0", fontfile=str(BETU))
        o.insert_font(fontname="F2", fontfile=str(BETU_EKEZET))
        self.ir(o, 24.0, 15.3, "8/12/26, 10:15 AM", 8)
        self.ir(o, 186.9, 15.3, "Tárolt cégkivonat - 13-09-990044 - Tölgyminta Kereskedelmi és Szolgáltató Kft", 8)
        self.ir(o, 24.0, 768.3, "https://www.e-cegjegyzek.hu/?cegadatlap/1309990044/TaroltCegkivonat", 8)
        self.ir(o, 576.9, 768.3, f"{n}/{osszes}", 8)
        return o

    def ir(self, o: pymupdf.Page, x: float, y: float, szoveg: str, meret: float = 9.0) -> float:
        """Kiírja a szöveget; az ő/ű betűket külön betűtípussal (külön szövegdarabként). Visszaadja a jobb szélét."""
        darab, betu = "", None
        for ch in szoveg + "\0":
            b = "F2" if ch in KULON else "F0"
            if ch == "\0" or (betu and b != betu):
                font = self.f2 if betu == "F2" else self.f0
                o.insert_text((x, y + meret * 0.8), darab, fontsize=meret, fontname=betu)
                x += font.text_length(darab, fontsize=meret)
                darab = ""
            darab += ch
            betu = b
        return x

    def darabok(self, o: pymupdf.Page, x: float, y: float, darabok: list[str], meret: float = 9.0) -> None:
        """Darabonként ír, a darabok között szóköz karakter nélkül, csak réssel."""
        for d in darabok:
            x = self.ir(o, x, y, d, meret) + self.f0.text_length(" ", fontsize=meret)


ADAT = dict(
    cgj="13-09-990044", nev="Tölgyminta Kereskedelmi és Szolgáltató Korlátolt Felelősségű Társaság",
    szekhely="2600 Vác, Minta köz 4.", adoszam="99000048-2-13", hataly="2026. augusztus 12.",
    cegforma="Korlátolt felelősségű társaság", bejegyezve="2018/06/11",
    kezbesitesi="info@tolgyminta.example", email="iroda@tolgyminta.example",
    tevekenysegek=[("6920 '25", "Számviteli, könyvelési, adótanácsadói tevékenység"),
                   ("7022 '25", "Üzletviteli tanácsadás")],
    tag_nev="Próbatölgy Vagyonkezelő Zártkörűen Működő Részvénytársaság", tag_cim="1111 Budapest, Mintakert u. 9.",
    tag_bizalmi="A cég tagja e jogállását bizalmi vagyonkezelőként szerezte meg.",  # a kivonat űrlapszövege
    vezeto="dr. Minta Ődön", anyja="Próba Őzike", tisztseg="ügyvezető (vezető tisztségviselő)",
)


def _meta(iro, o, y, valtozas=True):
    if valtozas:
        iro.ir(o, 84.8, y, "A változás időpontja: 2018/06/11"); y += 13
    iro.darabok(o, 84.8, y, ["Bejegyzés kelte:", "2018/06/14", "Közzétéve: 2018/06/16"]); y += 13
    iro.darabok(o, 84.8, y, ["Hatályos:", "2018/06/11 ..."]); y += 20
    return y


def _rovat(iro, o, y, szam, cim):
    iro.ir(o, 39.8, y, f"{szam}."); iro.ir(o, 84.8, y - 0.2, cim)
    return y + 13


def valodi_cegkivonat_pdf(ut: Path) -> dict:
    a = ADAT
    doc = pymupdf.open()
    iro = Iro(doc)
    o = iro.oldal(1, 3)
    iro.ir(o, 39.8, 106.0, "Tárolt Cégkivonat", 17)
    nev1, nev2 = a["nev"].split(" Korlátolt ")
    iro.darabok(o, 39.8, 130.6, ["A", f"Cg.{a['cgj']}", "cégjegyzékszámú", nev1])
    iro.darabok(o, 39.8, 143.4, ["Korlátolt " + nev2, f"({a['szekhely']};", f"adószám: {a['adoszam']})",
                                 f"cég {a['hataly']} napján hatályos adatai a"])
    iro.ir(o, 39.8, 156.2, "következők:")  # a mondat vége külön sorba tördelődik
    iro.ir(o, 39.8, 172.8, "I. Cégformától független adatok", 15)

    y = _rovat(iro, o, 196.1, 1, "Általános adatok")
    iro.ir(o, 84.8, y, f"Cégjegyzékszám:{a['cgj']}"); y += 13.5
    iro.ir(o, 84.8, y + 1, "Cégforma:"); iro.ir(o, 154.5, y, a["cegforma"]); y += 13
    iro.ir(o, 84.8, y, "Bejegyezve:"); iro.ir(o, 154.5, y, a["bejegyezve"]); y += 20
    for szam, cim, tetel, ertek in [(2, "A cég elnevezése", "2/2.", a["nev"]),
                                    (5, "A cég székhelye", "5/4.", a["szekhely"]),
                                    (6, "A cég telephelye(i)", "6/5.", "HU-2600 Vác, Minta köz 6."),
                                    (7, "A cég fióktelepe(i)", "7/2.", "SK-81101 Bratislava, Vzorová 2.")]:
        y = _rovat(iro, o, y, szam, cim)
        iro.ir(o, 39.8, y, tetel); iro.ir(o, 84.8, y, ertek); y += 12
        y = _meta(iro, o, y)

    y = _rovat(iro, o, y, 902, "A cég tevékenysége")
    kod, megn = a["tevekenysegek"][0]
    iro.ir(o, 39.8, y, "9/53."); iro.ir(o, 84.8, y - 0.3, kod)
    iro.ir(o, 129.8, y - 1, "Számviteli, könyvelési,"); y += 12.7
    iro.ir(o, 129.8, y, "adótanácsadói tevékenység"); y += 12.8
    iro.ir(o, 129.8, y, "Főtevékenység."); y += 12.8  # a valódi kivonatban vastag betűs, de nem jelölt
    y = _meta(iro, o, y)

    o = iro.oldal(2, 3)  # oldaltörés a rovaton belül, a böngésző fejlécével
    y = 29.6
    kod, megn = a["tevekenysegek"][1]
    iro.ir(o, 39.8, y, "9/65."); iro.ir(o, 84.8, y - 0.3, kod); iro.ir(o, 129.8, y, megn); y += 12
    y = _meta(iro, o, y)

    y = _rovat(iro, o, y, 13, "A vezető tisztségviselő(k), a képviseletre jogosult(ak) adatai")
    iro.ir(o, 39.8, y, "13/12."); iro.darabok(o, 84.8, y - 1, [a["vezeto"], f"(an.: {a['anyja']})"]); y += 14.5
    for s in ["Születési ideje: 1975/09/30", "2600 Vác, Teszt utca 22.", "Adóazonosító jel: 8999990044"]:
        iro.ir(o, 84.8, y, s); y += 12.7
    iro.darabok(o, 84.8, y, ["A képviselet módja:", "önálló"]); y += 12
    iro.ir(o, 84.8, y, f"A képviseletre jogosult tisztsége: {a['tisztseg']}"); y += 13.7
    iro.ir(o, 84.8, y, "A hiteles cégaláírási nyilatkozat vagy az ügyvéd által ellenjegyzett aláírás-minta "
                       "benyújtásra került."); y += 26
    iro.ir(o, 84.8, y, "Jogviszony kezdete: 2018/06/11"); y += 12
    y = _meta(iro, o, y)

    y = _rovat(iro, o, y, 21, "A cég adószáma")
    iro.ir(o, 39.8, y, "21/4.")
    for d in [["Adószám:", a["adoszam"] + "."], ["Közösségi adószám:", "HU99000048."],
              ["Adószám státusza:", "érvényes adószám"]]:
        iro.darabok(o, 84.8, y, d); y += 12.7
    y = _meta(iro, o, y + 6)

    y = _rovat(iro, o, y, 45, "A cég elektronikus elérhetősége")
    iro.ir(o, 39.8, y, "45/1.")
    iro.ir(o, 84.8, y, "A cég kézbesítési címe:"); iro.ir(o, 234.8, y, a["kezbesitesi"]); y += 12
    y = _meta(iro, o, y)
    # az e-mail cím külön tételben (a minta-PDF-ekben egy tételben áll – mindkét eset le van fedve)
    iro.ir(o, 39.8, y, "45/2."); iro.ir(o, 84.8, y, "A cég e-mail címe:"); iro.ir(o, 234.8, y, a["email"]); y += 12
    y = _meta(iro, o, y)

    y = _rovat(iro, o, y, 59, "A cég hivatalos elektronikus elérhetősége")
    iro.ir(o, 39.8, y, "59/1.")
    iro.ir(o, 84.8, y - 1, "A cég hivatalos elektronikus elérhetősége: 99000048#cegkapu"); y += 13
    y = _meta(iro, o, y)

    o = iro.oldal(3, 3)
    iro.ir(o, 39.8, 40.0, "II. Cégformától függő adatok", 15)
    y = _rovat(iro, o, 66.0, 1, "A tag(ok) adatai")
    iro.ir(o, 39.8, y, "1/25."); iro.ir(o, 84.8, y - 1, a["tag_nev"]); y += 13.8
    for s_ in [a["tag_cim"], "Cégjegyzékszám: 01-09-990077"]:
        iro.ir(o, 84.8, y, s_); y += 15
    for s_ in ["EUID: HUOCCSZ.01-09-990077", "A szavazati jog mértéke meghaladja az 50%-ot.", a["tag_bizalmi"],
               "A tagsági jogviszony kezdete: 2018/06/11"]:
        iro.ir(o, 84.8, y, s_); y += 12.8
    y = _meta(iro, o, y)
    y = _rovat(iro, o, y, 2, "A kültag(ok) adatai")  # Bt-nél
    iro.ir(o, 39.8, y, "2/3."); iro.darabok(o, 84.8, y - 1, ["Teszt Kornélia", "(an.: Minta Rózsa)"]); y += 13.8
    for s_ in ["Születési ideje: 1990/01/02", "6720 Szeged, Minta tér 3.", "A tagsági jogviszony kezdete: 2019/03/04"]:
        iro.ir(o, 84.8, y, s_); y += 12.8
    y = _meta(iro, o, y)
    iro.ir(o, 39.8, y + 8, "Készült: 2026/08/12 10:15:44. A szolgáltatott adatok a kibocsátás időpontjában "
                           "megegyeznek a cégnyilvántartó rendszer adataival.")
    doc.save(ut)
    return a
