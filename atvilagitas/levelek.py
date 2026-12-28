"""E-mail-tervezetek (⑦, ⑨): levélszövegek szövegfájlokból, okmánylista, Outlook-piszkozat (.eml).

A program csak tervezetet készít; a levelet a Partner nézi át és küldi el (⑦ lépés). Külső
szolgáltatást nem hív, a piszkozat egy helyi .eml fájl („X-Unsent: 1”: az Outlook megnyitáskor
küldésre kész, szerkeszthető levélként mutatja), a melléklettel együtt.

A levélszövegek nem a kódban vannak: a ``levelek`` mappa
szövegfájljait a cég Jegyzettömbbel szerkesztheti. A repositoryban csak az általános minta van
(``sablonok/levelek``); a cég saját szövegei nem kerülnek a Gitbe. Ha egy fájl hiányzik, a
program a mintából létrehozza.
"""
from __future__ import annotations

import mimetypes
import re
import shutil
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

from . import iratok

GYOKER = Path(__file__).resolve().parent.parent
MINTA_MAPPA = GYOKER / "sablonok" / "levelek"
LEVEL_MAPPA = GYOKER / "levelek"

SZERZODES, OKMANYBEKERES, EMLEKEZTETO = "szerzodes_kikuldes", "okmanybekeres", "emlekezteto"
MEGNEVEZES = {SZERZODES: "Keretszerződés és adatlap megküldése", OKMANYBEKERES: "Okmánybekérés",
              EMLEKEZTETO: "Hiánypótlási emlékeztető"}
VALTOZOK = ("ügyfél", "feladó", "okmánylista", "hiánylista")
ELORE_JELZES = 30  # nap: a hamarosan lejáró okmányt is bekérjük


@dataclass
class Level:
    targy: str
    szoveg: str
    ismeretlen: list[str]  # a szövegben maradt, a program által nem ismert {…} helyek


# ---------------------------------------------------------------------- levélszövegek
def fajl(nev: str, mappa: Path | None = None) -> Path:
    """A levélszöveg fájlja; ha még nincs, a mintából jön létre (az útmutatóval együtt)."""
    mappa = Path(mappa or LEVEL_MAPPA)
    ut = mappa / f"{nev}.txt"
    if not ut.exists():
        mappa.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MINTA_MAPPA / f"{nev}.txt", ut)
        utmutato = MINTA_MAPPA / "_útmutató.txt"
        if not (mappa / utmutato.name).exists():
            shutil.copy2(utmutato, mappa / utmutato.name)
    return ut


def beolvas(nev: str, mappa: Path | None = None) -> tuple[str, str]:
    """(tárgy, szövegsablon) a fájlból. Felépítés: „Tárgy: …”, „---”, majd a szöveg."""
    szoveg = fajl(nev, mappa).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    fej, sep, torzs = szoveg.partition("\n---\n")
    m = re.match(r"\s*Tárgy\s*:\s*(.*)", fej)
    if not sep or not m:
        raise ValueError(f"A levélszöveg ({nev}.txt) első sora „Tárgy: …”, a második „---” legyen.")
    return m[1].strip(), torzs.strip("\n")


def _feltetelek(szoveg: str, ertekek: dict[str, str]) -> str:
    """A „[ha: x]” … „[/ha]” rész csak akkor marad meg, ha az x érték nem üres."""
    def csere(m):
        return m[2] if ertekek.get(m[1].strip(), "").strip() else ""
    return re.sub(r"\[ha:\s*([^\]]+)\]\n?(.*?)\[/ha\]\n?", csere, szoveg, flags=re.S)


def kitolt(nev: str, mappa: Path | None = None, **ertekek: str) -> Level:
    """A levél tárgya és szövege a kitöltendő helyek cseréjével (pl. ``ügyfél=…``, ``okmánylista=…``)."""
    targy, szoveg = beolvas(nev, mappa)
    szoveg = _feltetelek(szoveg, ertekek)

    def csere(m):
        return ertekek.get(m[1].strip(), m[0])

    targy = re.sub(r"\{([^{}]+)\}", csere, targy)
    szoveg = re.sub(r"\{([^{}]+)\}", csere, szoveg)
    szoveg = re.sub(r"\n{3,}", "\n\n", szoveg).strip() + "\n"
    ismeretlen = sorted({m for m in re.findall(r"\{([^{}]+)\}", targy + szoveg)})
    return Level(targy, szoveg, ismeretlen)


# ---------------------------------------------------------------------- okmánylista
def _datum(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    return v if isinstance(v, date) else None


def okmany_allapota(szemely: dict, ma: date) -> str | None:
    """Miért kell okmánymásolatot kérni (None: nem kell) – a nyilvántartás adatai alapján (⑤)."""
    from .iratok import nem_szukseges
    if nem_szukseges(szemely):
        return None
    lejar = _datum(szemely.get("Okmány érvényessége"))
    if not lejar:
        return "nincs érvényes okmány rögzítve"
    if lejar < ma:
        return f"lejárt: {lejar:%Y.%m.%d.}"
    if lejar <= ma + timedelta(days=ELORE_JELZES):
        return f"hamarosan lejár: {lejar:%Y.%m.%d.}"
    return None


def okmanylista(szemelyek: list[dict], kijelolt: list[str], ma: date) -> str:
    """A kiválasztott személyek (Személy-azonosító) soronként; a lejárat oka zárójelben."""
    sorok = []
    for s in szemelyek:
        if s.get("Személy-azonosító") not in kijelolt:
            continue
        ok = okmany_allapota(s, ma) or ""
        megj = " (a korábban megküldött okmány lejárt)" if ok.startswith("lejárt") else \
            " (az okmány hamarosan lejár)" if ok.startswith("hamarosan") else ""
        sorok.append(f"- {s.get('Név')}{megj}")
    return "\n".join(sorok)


# ---------------------------------------------------------------------- melléklet, .eml
def szerzodesfajlok(mappa: Path, azonosito: str) -> list[Path]:
    """Az ügyfél kiküldhető szerződésfájljai (a program által készített, nem aláírt), a legújabb elöl."""
    hely = mappa / "Szerződés"
    if not hely.is_dir():
        return []
    fajlok = [f for f in hely.iterdir() if f.is_file() and not f.name.startswith("~$")
              and f"_{azonosito}_keretszerződés_adatlap" in f.name]
    return sorted(fajlok, key=lambda f: (f.name[:8], f.stat().st_mtime), reverse=True)


def szerzodes_kikuldesre_var(kikuldve, szerzodesek: list[Path]) -> bool:
    """Van kiküldendő szerződés: még nem küldtünk ki, vagy a legújabb szerződés a legutóbbi kiküldés után készült."""
    if not szerzodesek:
        return False
    if isinstance(kikuldve, datetime):
        kikuldve = kikuldve.date()
    if not isinstance(kikuldve, date):
        return not kikuldve
    return iratok.fajl_datuma(szerzodesek[0]) > kikuldve


def eml(targy: str, szoveg: str, cimzett: str = "", masolat: str = "",
        mellekletek: list[Path] | None = None) -> bytes:
    """Outlook-piszkozat (.eml, X-Unsent: 1) mellékletekkel: megnyitáskor szerkeszthető, küldésre kész levél."""
    m = EmailMessage()
    m["To"] = cimzett
    if masolat.strip():
        m["Cc"] = masolat
    m["Subject"] = targy
    m["X-Unsent"] = "1"
    m.set_content(szoveg)
    for f in mellekletek or []:
        tipus = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        fo, al = tipus.split("/", 1)
        m.add_attachment(Path(f).read_bytes(), maintype=fo, subtype=al, filename=f.name)
    return bytes(m)
