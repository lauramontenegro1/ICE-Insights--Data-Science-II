@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto failed
)
if not exist ".venv\taskbridge-installed" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
  echo ready > ".venv\taskbridge-installed"
)
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup failed. Check Python, internet access and README.md.
pause
exit /b 1
