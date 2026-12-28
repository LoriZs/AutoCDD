@echo off
rem kornyezet.bat - a .venv kornyezet ellenorzese, szukseg eseten letrehozasa vagy javitasa.
rem Az Inditas.bat, a Meres_PDF.bat es a Szerkezet_PDF.bat hivja, a program mappajabol:
rem     call meres\kornyezet.bat csomaglista.txt modul1 [modul2 ...]
rem A hivo elozoleg torli a PYTHONHOME es a PYTHONPATH valtozot (csak a sajat futasa idejere).

rem Minden szukseges modul megvan? (Ha a .venv serult, a python.exe itt mar hibat jelez.)
if not exist ".venv\Scripts\python.exe" goto :keres
".venv\Scripts\python.exe" -c "import sys, importlib.util as u; sys.exit(any(u.find_spec(m) is None for m in sys.argv[2:]))" %* >nul 2>nul
if not errorlevel 1 exit /b 0

:keres
rem A gepen telepitett, megfelelo verzioju Python: elobb a "py" indito, utana a PATH szerinti python.
set "ALAP_PYTHON=py -3"
call :megfelel
if not errorlevel 1 goto :elokeszit
set "ALAP_PYTHON=python"
call :megfelel
if not errorlevel 1 goto :elokeszit

echo.
echo HIBA: ezen a gepen nem talalhato megfelelo Python (3.11 vagy ujabb kell, ajanlott: 3.14).
echo   1. Toltse le: https://www.python.org/downloads/
echo   2. A telepito elso ablakaban pipalja be: "Add python.exe to PATH".
echo   3. A telepites utan inditsa ujra ezt a programot.
echo Ha nincs telepitesi joga, kerje az informatikus segitseget.
exit /b 1

:elokeszit
%ALAP_PYTHON% meres\elokeszites.py %1
if errorlevel 1 exit /b 1
exit /b 0

:megfelel
%ALAP_PYTHON% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 exit /b 1
if not "%errorlevel%"=="0" exit /b 1
exit /b 0
