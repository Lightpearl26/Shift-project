@echo off
rem Starts two games linked on this computer: Kael in one window, Sora in the other.
chcp 65001 >nul
cd /d "%~dp0"
title Shift a deux
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo L'environnement Python du projet ^(dossier .venv^) est introuvable.
    echo Installez le projet comme l'explique README.md, puis relancez Duo.bat.
    echo.
    pause
    exit /b 1
)
rem The first one runs the level given to this file, or Mecaniques. After the level, the word
rem brouillons plays what the editor has not published yet.
set "NIVEAU=%~1"
if "%NIVEAU%"=="" set "NIVEAU=Mecaniques"
set "OPTION="
if /i "%~2"=="brouillons" set "OPTION=--brouillons"
start "" ".venv\Scripts\python.exe" game.py --heberger "%NIVEAU%" --local %OPTION%
start "" ".venv\Scripts\python.exe" game.py --rejoindre 127.0.0.1 %OPTION%
