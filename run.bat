@echo off
chcp 65001 >nul
echo ========================================
echo Uruchamianie aplikacji OTDR Reporter
echo ========================================

REM Aktywuj venv i uruchom aplikację
call venv\Scripts\activate.bat
python app.py

REM Zatrzymaj okno po zamknięciu aplikacji (jeśli nie w trybie share)
pause
