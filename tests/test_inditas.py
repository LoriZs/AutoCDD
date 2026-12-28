"""Az indítófájlok hibakezelése: régi PYTHONHOME, hiányzó Python, sérült .venv (hálózat nélkül)."""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

from meres import elokeszites

GYOKER = Path(__file__).resolve().parent.parent
INDITOK = ["Inditas.bat", "Meres_PDF.bat", "Szerkezet_PDF.bat"]
csak_windows = pytest.mark.skipif(sys.platform != "win32", reason="a .bat fájlok csak Windowson futnak")


@pytest.fixture
def masolat(tmp_path):
    """A program indítófájljai egy szóközt, ékezetet és zárójelet tartalmazó útvonalon."""
    cel = tmp_path / "Próba mappa (gépen)"
    (cel / "meres").mkdir(parents=True)
    for nev in [*INDITOK, "requirements.txt", "requirements-meres.txt", "meres/kornyezet.bat", "meres/elokeszites.py"]:
        shutil.copy(GYOKER / nev, cel / nev)
    return cel


def _futtat(mappa: Path, bat: str, bemenet: str = "", **kornyezet) -> tuple[int, str]:
    e = subprocess.run(["cmd", "/c", ".\\" + bat], cwd=mappa, input=bemenet.encode(), capture_output=True, timeout=60,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", **kornyezet})
    return e.returncode, (e.stdout + e.stderr).decode("utf-8", "replace")


@pytest.mark.parametrize("nev", [*INDITOK, "meres/kornyezet.bat"])
def test_bat_ascii_es_crlf(nev):
    tartalom = (GYOKER / nev).read_bytes()
    assert tartalom.isascii()
    assert tartalom.count(b"\n") == tartalom.count(b"\r\n")


@csak_windows
@pytest.mark.parametrize("bat", INDITOK)
def test_regi_pythonhome_nem_akadaly_es_a_serult_venv_megmarad(masolat, bat):
    """Hibajelentés alapján: a régi Pythonra mutató PYTHONHOME mellett a Python el sem indult."""
    venv.create(masolat / ".venv", with_pip=False)  # félbemaradt környezet: van python.exe, de nincs pip
    kod, ki = _futtat(masolat, bat, PYTHONHOME=r"C:\Nincs\Python38", PYTHONPATH=r"C:\Nincs\Python38\Lib")
    assert kod == 1
    assert "encodings" not in ki and "nem talalhato megfelelo Python" not in ki
    assert "hiányos vagy sérült" in ki and "változatlan maradt" in ki  # válasz nélkül nem töröl
    assert (masolat / ".venv" / "Scripts" / "python.exe").exists()


@csak_windows
@pytest.mark.parametrize("bat", INDITOK)
def test_hianyzo_python(masolat, bat):
    rendszer = os.environ["SystemRoot"] + r"\System32"
    kod, ki = _futtat(masolat, bat, PATH=rendszer)
    assert kod == 1
    assert "nem talalhato megfelelo Python" in ki and "python.org" in ki
    assert not (masolat / ".venv").exists()


@pytest.fixture
def letrehozasok(monkeypatch):
    hivasok = []
    monkeypatch.setattr(elokeszites.venv, "create", lambda cel, with_pip: hivasok.append(Path(cel)))
    return hivasok


@pytest.mark.parametrize("valasz,torol", [("i", True), ("igen", True), ("n", False), ("", False)])
def test_serult_venv_csak_igenre_torlodik(tmp_path, monkeypatch, letrehozasok, valasz, torol):
    cel = tmp_path / ".venv"
    (cel / "Scripts").mkdir(parents=True)
    (cel / "Scripts" / "python.exe").write_bytes(b"")  # nem futtatható
    monkeypatch.setattr("builtins.input", lambda _: valasz)
    assert elokeszites.letrehoz(cel) is torol
    assert cel.exists() is not torol
    assert letrehozasok == ([cel] if torol else [])


def test_uj_venv_kerdes_nelkul(tmp_path, monkeypatch, letrehozasok):
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("nem kellett volna kérdezni"))
    assert elokeszites.letrehoz(tmp_path / ".venv")
    assert letrehozasok == [tmp_path / ".venv"]


def test_zarolt_venv_hibauzenet(tmp_path, monkeypatch, letrehozasok, capsys):
    (tmp_path / ".venv").mkdir()
    monkeypatch.setattr("builtins.input", lambda _: "i")

    def zarolt(_):
        raise PermissionError("használatban")
    monkeypatch.setattr(elokeszites.shutil, "rmtree", zarolt)
    assert not elokeszites.letrehoz(tmp_path / ".venv")
    assert "nem sikerült" in capsys.readouterr().out


def test_regi_python_uzenet(monkeypatch, capsys):
    monkeypatch.setattr(elokeszites, "MIN_VERZIO", (99, 0))
    assert elokeszites.main() == 1
    assert "túl régi" in capsys.readouterr().out
