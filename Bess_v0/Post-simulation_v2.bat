@echo off

Pushd "R:\Aplicaciones\ProgAutomatizationCore\Binarios\"
R:\Aplicaciones\ProgAutomatizationCore\Binarios\ProgAutomatizationCore.exe "%SOLUTION_0%

prorrata "%SOLUTION_0%
intercambios "%SOLUTION_0%

REM 2) Verificar la libreria 'uv'
python -c "import uv" >nul 2>&1
IF ERRORLEVEL 1 (
    echo La libreria 'uv' NO esta instalada. Instalando...
    pip install uv
    IF ERRORLEVEL 1 (
        echo ERROR: No se pudo instalar 'uv'.
        pause
        exit /b 1
    ) ELSE (
        echo 'uv' se instalo correctamente.
    )
) ELSE (
    echo La libreria 'uv' ya esta disponible.
)

REM 3) Definir ruta del script en UNC y comprobar existencia
set "CODE_SHARE=R:\Aplicaciones\BESS\Read_bess\Bess_v0"
set "CODE_FILE=codigo_feo.py"

echo Verificando existencia de "%CODE_SHARE%\%CODE_FILE%"...
if not exist "%CODE_SHARE%\%CODE_FILE%" (
    echo ERROR: No se encontro el archivo de codigo en la ruta de red.
    echo    Por favor verifica que:
    echo    1. El servidor "\\srv-operacion" sea el correcto.
    echo    2. El recurso compartido "Aplicaciones" exista.
    echo    3. Tienes permisos de lectura.
    pause
    exit /b 1
)

REM 4) Mapear la ruta UNC y entrar (pushd crea unidad temporal)
pushd "%CODE_SHARE%"
IF ERRORLEVEL 1 (
    echo ERROR: No se pudo acceder a "%CODE_SHARE%".
    echo    Revisa conectividad, permisos y nombre de servidor.
    pause
    exit /b 1
)

REM 5) Ejecutar el script con uv y pasar SOLUTION_0
echo.
echo Ejecutando %CODE_FILE% con carpeta: "%SOLUTION_0%"
echo.
uv run "%CODE_FILE%" "%SOLUTION_0%"
set "RC=%ERRORLEVEL%"

REM 6) Volver al directorio original y liberar mapeo
popd

REM 7) Informar resultado
if %RC% neq 0 (
    echo ERROR: El script devolvio codigo de error %RC%.
) else (
    echo Script ejecutado correctamente.
)
