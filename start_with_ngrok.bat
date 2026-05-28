@echo off
echo ========================================
echo   AC_TELEMETRY - Lancement avec Ngrok
echo ========================================
echo.

REM Verifie si Python est installe
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH
    pause
    exit /b 1
)

REM Verifie si Ngrok est installe
where ngrok >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Ngrok n'est pas installe ou pas dans le PATH
    echo.
    echo Pour installer Ngrok:
    echo   1. Téléchargez depuis: https://ngrok.com/download
    echo   2. Décompressez ngrok.exe
    echo   3. Placez ngrok.exe dans ce dossier OU ajoutez-le au PATH
    echo.
    pause
    exit /b 1
)

echo [1/3] Demarrage du serveur Python...
start "AC_TELEMETRY Server" python server.py

echo.
echo [2/3] Attente de 3 secondes pour le demarrage du serveur...
timeout /t 3 /nobreak >nul

echo.
echo [3/3] Demarrage de Ngrok...
echo.
echo ========================================
echo   IMPORTANT - Copiez l'URL HTTPS ci-dessous
echo   Exemple: https://xxxx-xx-xx-xx-xx.ngrok-free.app
echo ========================================
echo.
echo Ouvrez cette URL sur votre telephone (5G/WiFi)
echo.
echo Appuyez sur Ctrl+C pour arreter Ngrok et le serveur
echo.

ngrok http 8080

REM Si ngrok s'arrete, on arrete aussi le serveur
echo.
echo Arret du serveur...
taskkill /FI "WINDOWTITLE eq AC_TELEMETRY Server*" /F >nul 2>&1

pause

