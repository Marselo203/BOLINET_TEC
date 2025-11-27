@echo off
setlocal
set PROJECT_DIR=C:\Users\WSL2 UBUNTU\Desktop\ProyectoSIMS
cd /d "%PROJECT_DIR%"
call .\.venv\Scripts\activate.bat
REM Asegúrate de tener TIGO_EMAIL y TIGO_PASSWORD en el entorno del usuario
python manage.py run_tigo >> "%PROJECT_DIR%\logs\run_tigo.log" 2>&1
endlocal
