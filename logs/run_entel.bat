@echo off
setlocal
set PROJECT_DIR=C:\Users\WSL2 UBUNTU\Desktop\ProyectoSIMS
cd /d "%PROJECT_DIR%"
call .\.venv\Scripts\activate.bat
REM Ejecuta y deja log (append)
python manage.py run_entel  >> "%PROJECT_DIR%\logs\run_entel.log" 2>&1
endlocal
