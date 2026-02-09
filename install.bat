@echo off
chcp 65001 >nul
echo ========================================
echo Instalacja środowiska wirtualnego
echo ========================================

REM Utwórz venv jeśli nie istnieje
if not exist venv (
    python -m venv venv
    echo Utworzono venv
) else (
    venv już istnieje
)

REM Aktywuj venv i zainstaluj zależności
echo.
echo Instalacja zależności...
call venv\Scripts\activate.bat
pip install -r requirements.txt

echo.
echo ========================================
echo Instalacja zakonczona!
echo ========================================
echo Uruchom aplikacje poleceniem: run.bat
pause
