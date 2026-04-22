@echo off
rem 2) Activar el env SSCC
call conda activate SSCC || (
    echo [ERROR] No existe el env SSCC. & pause & exit /b 1
)

rem 3) Asegurar uv
python -c "import uv" 2>nul || (
    echo Instalando uv...
    pip install uv || (pause & exit /b 1)
)

rem 4) Preguntar carpeta BD
set /p "BD_DIR=Carpeta que contiene la BD .accdb: "

rem 5) Ejecutar con uv
set "SCRIPT=E:\Aplicaciones\BESS_access\Read_bess\Bess_v0\BESS_access.py"
echo ---------- Ejecutando ----------
uv run "%SCRIPT%" "%BD_DIR%"
echo ---------- Fin -----------------
echo RC=%ERRORLEVEL%
pause
