@echo off
rem Starts the level editor.
chcp 65001 >nul
cd /d "%~dp0"
title Éditeur Shift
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
    echo L'éditeur s'est arrêté à cause d'une erreur. Le détail est au-dessus et dans cache\logs.
    echo Relancez Editeur.bat : votre travail non enregistré vous sera proposé.
    echo.
    pause
    exit /b 1
)
