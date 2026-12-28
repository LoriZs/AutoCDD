"""A kezdő kockázatitényező-táblázat (``kockazati_tenyezok.xlsx``) előállítása.

Alapértelmezés: minta változat „cégszabályzat” forrásjelöléssel (kipróbáláshoz, tesztekhez).
A cég saját példánya a szabályzat nevével és forrásjelölésével, például:

    .venv\\Scripts\\python.exe szabalyzat\\kockazati_tenyezok_keszitese.py ^
        --forras "<a cég szabályzatának rövid neve>" --nev "<a szabályzat címe>" ^
        --valtozat 2022.01.01 --hatalybalepes 2022-01-01

A ``szabalyzat`` mappa xlsx-fájljai nem kerülnek a Gitbe (a cég belső szabályzatából
származó szöveg és a cég neve nem lehet a nyilvános repositoryban). A meglévő táblázatot
a script csak a ``--felulir`` kapcsolóval írja felül, mert azt a cég már szerkeszthette.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from atvilagitas.tenyezotabla import keszit  # noqa: E402

CEL = Path(__file__).with_name("kockazati_tenyezok.xlsx")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--kimenet", type=Path, default=CEL)
    p.add_argument("--forras", default="cégszabályzat", help="a forrás oszlopba kerülő név")
    p.add_argument("--nev", default="Cégszabályzat (minta)", help="a Szabályzat lapra kerülő név")
    p.add_argument("--valtozat", default="2022.01.01")
    p.add_argument("--hatalybalepes", type=date.fromisoformat, default=date(2022, 1, 1))
    p.add_argument("--felulir", action="store_true", help="a meglévő táblázat felülírása")
    a = p.parse_args()
    if a.kimenet.exists() and not a.felulir:
        sys.exit(f"A táblázat már létezik: {a.kimenet}. Felülíráshoz: --felulir")
    print("Elkészült:", keszit(a.kimenet, a.forras, a.nev, a.valtozat, a.hatalybalepes))
