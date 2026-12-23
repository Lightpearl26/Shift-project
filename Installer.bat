@echo off
rem Installe tout ce qu'il faut pour jouer, creer des niveaux et lancer les tests.
rem Peut etre relance sans risque : ce qui est deja installe est garde.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    py -3.13 -m venv .venv 2>nul || python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo Python 3.13 est introuvable. Installez-le depuis https://www.python.org puis relancez Installer.bat.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo L'installation a echoue : le message est au-dessus.
    pause
    exit /b 1
)

echo.
echo C'est pret. Pour lancer les tests : .venv\Scripts\python -m pytest
pause
