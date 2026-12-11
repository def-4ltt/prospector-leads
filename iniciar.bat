@echo off
title Prospector de Leads
cd /d "%~dp0"
if not exist .venv (
    echo Primeira execucao: preparando o ambiente, aguarde 1-2 minutos...
    python -m venv .venv || "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m venv .venv
    .venv\Scripts\python -m pip install -q -r requirements.txt
)
rem Evita o pedido de e-mail do Streamlit na primeira execucao
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
    mkdir "%USERPROFILE%\.streamlit" 2>nul
    > "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
    >> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""
)
echo.
echo  Prospector de Leads aberto no navegador: http://localhost:8501
echo  Para encerrar, feche esta janela.
echo.
.venv\Scripts\python -m streamlit run app.py
