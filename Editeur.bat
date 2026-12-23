@echo off
rem Starts the level editor.
chcp 65001 >nul
cd /d "%~dp0"
title Editeur Shift
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo L'environnement Python du projet ^(dossier .venv^) est introuvable.
    echo Installez le projet comme l'explique README.md, puis relancez Editeur.bat.
    echo.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" editor.py
if not "%ERRORLEVEL%"=="0" (
    echo.
    echo L'editeur s'est arrete a cause d'une erreur. Le detail est au-dessus et dans cache\logs.
    echo Relancez Editeur.bat : votre travail non enregistre vous sera propose.
    echo.
    pause
    exit /b 1
)
