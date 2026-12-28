@echo off
rem Inditas.bat - az ugyfel-atvilagitasi program inditasa (dupla kattintas).
rem Elso inditaskor letrehozza a .venv kornyezetet es telepiti a csomagokat.
setlocal
rem Egy regebbi Python PYTHONHOME vagy PYTHONPATH beallitasa megakadalyozna az inditast.
rem Itt csak ennek az ablaknak a futasa idejere toroljuk, a gep beallitasa nem valtozik.
set "PYTHONHOME="
set "PYTHONPATH="
cd /d "%~dp0"

call meres\kornyezet.bat requirements.txt streamlit pymupdf openpyxl pandas docxtpl holidays
if errorlevel 1 goto :hiba

echo A program indul, a bongeszo hamarosan megnyilik.
echo Ezt az ablakot ne zarja be, amig a programot hasznalja.
start "" /min cmd /c "timeout /t 4 /nobreak >nul & start http://localhost:8501"
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto :hiba
exit /b 0

:hiba
echo.
pause
exit /b 1
