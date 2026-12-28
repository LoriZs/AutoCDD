@echo off
rem Szerkezet_PDF.bat - huzza ra a PDF-et: maszkolt szerkezetleiras keszul melle.
rem Elso inditaskor letrehozza a .venv kornyezetet (meres\kornyezet.bat).
setlocal
rem Egy regebbi Python PYTHONHOME vagy PYTHONPATH beallitasa megakadalyozna az inditast.
rem Itt csak ennek az ablaknak a futasa idejere toroljuk, a gep beallitasa nem valtozik.
set "PYTHONHOME="
set "PYTHONPATH="
cd /d "%~dp0"

call meres\kornyezet.bat requirements-meres.txt pymupdf openpyxl
if errorlevel 1 goto :hiba

".venv\Scripts\python.exe" -m meres.huzd_ra --szerkezet %*
rem A huzd_ra maga var az Enterre; nem nulla kod csak varatlan hibanal jon.
if errorlevel 1 goto :hiba
exit /b 0

:hiba
echo.
pause
exit /b 1
