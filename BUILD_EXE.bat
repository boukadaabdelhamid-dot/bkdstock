@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title BKDStock - Windows build

echo.
echo BKDStock — Build Windows EXE
echo.
python --version
if errorlevel 1 (
    echo Python 3 is required. Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Installing build requirements...
python -m pip install --upgrade -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed.
    pause
    exit /b 1
)

if not exist "bkdstock_corrige.py" (
    echo bkdstock_corrige.py was not found.
    pause
    exit /b 1
)

if not exist "desktop_update_public_key.pem" (
    echo The desktop update public key file is missing.
    pause
    exit /b 1
)

python -c "from cryptography.hazmat.primitives import serialization; from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey; key=serialization.load_pem_public_key(open('desktop_update_public_key.pem','rb').read()); assert isinstance(key, Ed25519PublicKey)"
if errorlevel 1 (
    echo Replace desktop_update_public_key.pem with the matching public key before building.
    pause
    exit /b 1
)

echo Building BKDStock.exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name "BKDStock" ^
    --add-data "desktop_update_public_key.pem;." ^
    --collect-all cryptography ^
    --hidden-import "cryptography.hazmat.primitives.asymmetric.ed25519" ^
    "bkdstock_corrige.py"

if errorlevel 1 (
    echo Build failed. Review the PyInstaller output above.
    pause
    exit /b 1
)

if not exist "dist\BKDStock.exe" (
    echo Build completed without producing dist\BKDStock.exe.
    pause
    exit /b 1
)

echo.
echo Build successful: dist\BKDStock.exe
echo Keep bkdstock.db and your existing program settings when updating.
echo.
pause
