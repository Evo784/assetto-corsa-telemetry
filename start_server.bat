@echo off
echo ========================================
echo   AC_TELEMETRY - Serveur de Telemetrie
echo ========================================
echo.

REM Verifie si Python est installe
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH
    echo Installez Python depuis https://www.python.org/
    pause
    exit /b 1
)

echo [1/2] Verification des dependances...
python -m pip install -r requirements.txt

if errorlevel 1 (
    echo [ERREUR] Echec de l'installation des dependances
    pause
    exit /b 1
)

echo.
echo [2/2] Demarrage du serveur...
echo.
python server.py

pause

