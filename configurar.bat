@echo off
title Configuracao do Bot Diario Oficial
cd /d "%~dp0"
echo ============================================
echo   CONFIGURACAO DO BOT DIARIO OFICIAL PI
echo ============================================
echo.

REM Verifica se o Python esta instalado
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRO] Python nao encontrado!
    echo.
    echo Por favor, instale o Python em:
    echo https://www.python.org/downloads/
    echo.
    echo IMPORTANTE: Marque a opcao "Add Python to PATH" durante a instalacao!
    echo.
    pause
    exit /b
)

echo [OK] Python encontrado!
echo.
echo Instalando dependencias...
echo.

pip install python-telegram-bot[job-queue] selenium webdriver-manager PyMuPDF requests

echo.
echo ============================================
echo   INSTALACAO CONCLUIDA!
echo ============================================
echo.
echo Para iniciar o bot, execute: diario_bot.bat
echo.
echo Para iniciar automaticamente com o Windows:
echo 1. Pressione Win+R
echo 2. Digite: shell:startup
echo 3. Copie o arquivo "diario_bot.bat" para essa pasta
echo.
pause
