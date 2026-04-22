# -*- coding: utf-8 -*-
# %%
# /// script
# dependencies = [
# "sqlalchemy==2.0.34",
# "sqlalchemy-access==2.0.3",
# "polars==1.26.0",
# "pandas==2.2.2",
# "pyarrow==16.1.0",
# "openpyxl==3.1.5"
# ]
# ///

"""
@author: Gabriel Maldonado Avendano
@editor: 
@email:gabriel.maldonado@coordinador.cl
Modificación PID maria.perez@coordinador.cl 06/08/2025
"""

import sys
import os
from typing import Tuple
import urllib.parse
from sqlalchemy import create_engine, text
import polars as pl
import pandas as pd
import shutil
from pathlib import Path

###############################################################################
################################ LECTOR #######################################
###############################################################################

"""
Lee el contenido de un archivo .sql y retorna el string con la consulta.
"""
def leer_consulta_sql(ruta_sql: Path) -> str:
    
    # Aseguramos que sea Path la entrada
    ruta_sql = Path(ruta_sql)
    print(ruta_sql)
    
    return ruta_sql.read_text(encoding="utf-8")

"""
Ejecuta una consulta SQL (cadena) contra una base de Access (db_path: Path)
y devuelve un DataFrame de Polars.
"""
def ejecutar_consulta_y_convertir_a_polars(db_path: Path, 
                                           consulta_sql: str) -> pl.DataFrame:
    db_path = Path(db_path)
    # Cadena de conexión ODBC para Access
    conn_str = (
        r"Driver={Microsoft Access Driver (*.mdb, *.accdb)};"
        f"DBQ={db_path};"
    )
    # Codificar la cadena para SQLAlchemy
    quoted = urllib.parse.quote_plus(conn_str)
    # Crear engine con SQLAlchemy
    engine = create_engine(f"access+pyodbc:///?odbc_connect={quoted}")

    # Ejecutar la consulta usando el engine (evita el warning de pandas)
    with engine.connect() as connection:
        df_pandas = pd.read_sql_query(consulta_sql, connection)

    # Convertir a Polars
    return pl.from_pandas(df_pandas)

"""
Esta función principal:
1. Lee las consultas SQL desde sus archivos.
2. Ejecuta cada consulta contra la base de datos.
3. Retorna tres DataFrames de polars correspondientes a:
   - la carga de las baterías,
   - la generación de las centrales,
   - la transmisión de las líneas.

Parámetros:
----------
db_path : str
    Ruta al archivo (o cadena de conexión) de la base de datos.
ruta_sql_carga_baterias : Path
    Ruta al archivo .sql que contiene la consulta para la carga de las baterías.
ruta_sql_generacion : Path
    Ruta al archivo .sql que contiene la consulta para la generación de las centrales.
ruta_sql_transmision : Path
    Ruta al archivo .sql que contiene la consulta para la transmisión de las líneas.

Retorna:
--------
(df_baterias, df_generacion, df_transmision) : Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]
    Tupla de DataFrames de polars con los resultados de cada consulta.
"""
def lector(db_path: Path,
           ruta_sql_carga_baterias: Path,
           ruta_sql_generacion: Path,
           ruta_sql_transmision: Path
           ) -> Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    
    # Asegurar que todos sean Path
    db_path = Path(db_path)
    ruta_sql_carga_baterias = Path(ruta_sql_carga_baterias)
    ruta_sql_generacion     = Path(ruta_sql_generacion)
    ruta_sql_transmision    = Path(ruta_sql_transmision)
    
    # 1. Leer las consultas SQL desde sus archivos
    sql_carga_baterias = leer_consulta_sql(ruta_sql_carga_baterias)
    sql_generacion = leer_consulta_sql(ruta_sql_generacion)
    sql_transmision = leer_consulta_sql(ruta_sql_transmision)
    # 2. Ejecutar cada consulta y convertir a DataFrame de polars
    df_baterias = ejecutar_consulta_y_convertir_a_polars(db_path, sql_carga_baterias)
    df_generacion = ejecutar_consulta_y_convertir_a_polars(db_path, sql_generacion)
    df_transmision = ejecutar_consulta_y_convertir_a_polars(db_path, sql_transmision)

    # 3. Retornar los tres DataFrames
    return df_baterias, df_generacion, df_transmision

###############################################################################
############################### COMPUTO #######################################
###############################################################################


"""
Lee un archivo Excel y lo convierte en un DataFrame de polars.

Parámetros:
  ruta_excel: Ruta del archivo Excel.
  
Retorna:
  DataFrame de polars con el contenido del Excel.
"""
def leer_excel_a_polars(ruta_excel: Path) -> pl.DataFrame:
    
    # Polars no tiene lector nativo para Excel, por ello se usa pandas y se convierte
    df_pandas = pd.read_excel(ruta_excel)
    return pl.from_pandas(df_pandas)

"""
Une el DataFrame del Excel con los DataFrames de información (baterías, 
generación y líneas) y realiza el cálculo para asignar la carga a 
'charge_grid' o a 'charge_gen' según se cumplan las condiciones:
  
  - Si 'Carga' > 0 y 
  - La inyección de la 'Central Renovable Asociada' (columna Inyeccion) > 0, 
      se revisa el 'Flow' de la 'Línea':
         - Si el 'Flow' es negativo se asigna 'Carga' a 'charge_grid'
         - De lo contrario se asigna 'Carga' a 'charge_gen'
  
Si las condiciones no se cumplen se asigna 0.
"""
def calculo_carga_bess(
    df_bess: pl.DataFrame,
    df_baterias: pl.DataFrame,
    df_generacion: pl.DataFrame,
    df_transmision: pl.DataFrame
) -> pl.DataFrame:
    
    # Seleccionar y renombrar las columnas necesarias de cada DataFrame
    df_baterias_sel = df_baterias.select(["Batería", "Propiedad", "datetime", 
                                          "data_key", "data_period", "value", 
                                          "membership_id", "model_id", 
                                          "phase_id", "period_type_id", 
                                          "band_id", "sample_id", 
                                          "timeslice_id"
                                          ]).rename({"value": "Carga_bateria"})
    df_generacion_sel = df_generacion.select(["generator", "datetime", 
                                              "data_period", "value"
                                              ]).rename({"value": "Inyeccion_Generador"})
    df_transmision_sel = df_transmision.select(["line", "datetime", "data_period", "value"]).rename({"value": "Flujo_Linea"})
    
    # Realizar los joins usando las claves de identificación y la columna 'datetime'
    # JOIN con baterías
    df = df_bess.join(
        df_baterias_sel, 
        left_on=["BESS"], 
        right_on=["Batería"],
        how="left"
    )
    
    # JOIN con generación
    df = df.join(
        df_generacion_sel, 
        left_on=["Central Renovable Asociada", "datetime", "data_period"], 
        right_on=["generator", "datetime", "data_period"],
        how="left"
    )
    
    # JOIN con transmisión
    df = df.join(
        df_transmision_sel, 
        left_on=["Línea", "datetime", "data_period"], 
        right_on=["line", "datetime", "data_period"],
        how="left"
    )
    
    # Cálculo de las columnas 'charge_grid' y 'charge_gen'
    df = df.with_columns([
    # Cálculo para charge_gen:
    pl.when(
          # Caso 1: Si hay carga, la inyección es mayor a 0 y el flujo es positivo estricto
          (pl.col("Carga_bateria") > 0) &
          (pl.col("Inyeccion_Generador") > 0) &
          (pl.col("Flujo_Linea") >= 0)
    )
      .then(pl.col("Carga_bateria"))
      .when(
          # Caso 2: Si hay carga, la inyección es positiva pero menor a la carga y el flujo es negativo
          (pl.col("Carga_bateria") > 0) &
          (pl.col("Inyeccion_Generador") > 0) &
          (pl.col("Inyeccion_Generador") < pl.col("Carga_bateria")) &
          (pl.col("Flujo_Linea") < 0)
      )
      .then(pl.col("Inyeccion_Generador").abs())
      .otherwise(0)
      .alias("charge_gen"),
      
    # Cálculo para charge_grid:
    pl.when(
          # Condición especial: Si el tipo de BESS es "BESS SA", se asigna toda la carga
          pl.col("Tipo de BESS") == "BESS SA"
    )
      .then(pl.col("Carga_bateria"))
      .when(
          # Caso 3: Si hay carga, la inyección es igual a 0 y el flujo es negativo
          (pl.col("Carga_bateria") > 0) &
          (pl.col("Inyeccion_Generador") == 0) &
          (pl.col("Flujo_Linea") < 0)
      )
      .then(pl.col("Carga_bateria"))
      .when(
          # Caso 2: Cuando la inyección es positiva (pero menor a la carga) y el flujo es negativo,
          # se asigna el valor absoluto de (Carga_bateria – Inyeccion_Generador).
          (pl.col("Carga_bateria") > 0) &
          (pl.col("Inyeccion_Generador") > 0) &
          (pl.col("Inyeccion_Generador") < pl.col("Carga_bateria")) &
          (pl.col("Flujo_Linea") < 0)
       ).then(
          # diferencia entre carga y generación, absoluto
          (pl.col("Carga_bateria") - pl.col("Inyeccion_Generador")).abs())
      .otherwise(0)
      .alias("charge_grid")
      ])
     
    return df.rename({
        "BESS":"Nombre_bateria","Línea":"Línea_bateria", "datetime":"Hora", 
        "data_period":"period_id"})

###############################################################################
############################# POLARS2ACCESS ###################################
###############################################################################
"""
1) Copia la BD original (db_path: Path) a un nuevo archivo con nombre
       `new_db_name` + misma extensión.
    2) Conecta a esa copia y:
       a) Asegura la existencia de las propiedades 'charge_grid' y 'charge_gen'.
       b) Recupera/crea su property_id.
       c) Recorre cada fila de `df`, convirtiéndolo a pandas internamente,
          inserta/recupera key_id en t_key e inserta el valor en t_data_0.
    3) Devuelve la ruta (Path) del nuevo archivo de BD modificado.
"""

def polars2access(
    df: pl.DataFrame,
    db_path: Path,
    new_db_name: str
) -> Path:
    
    # 0) Preparar la copia de la base de datos en la MISMA carpeta
    db_path = Path(db_path).resolve()                         # Model … Solution.accdb
    new_db_path = db_path.parent / f"{db_path.stem}_BESS{db_path.suffix}"
    #   → Model Test15d Solution_BESS.accdb

    shutil.copy2(db_path, new_db_path)        # copia física de la BD
    print(f"Copia creada en: {new_db_path}")  # (opcional) mensaje de confirmación


    # 1) Convertir el DataFrame de Polars a pandas
    df_pd = df.to_pandas()

    # 2) Crear engine SQLAlchemy para Access
    conn_str = (
        r"Driver={Microsoft Access Driver (*.mdb, *.accdb)};"
        f"DBQ={new_db_path};"
    )
    quoted = urllib.parse.quote_plus(conn_str)
    engine = create_engine(f"access+pyodbc:///?odbc_connect={quoted}")

    # 3) Ejecutar dentro de transacción SQLAlchemy
    with engine.begin() as conn:
        # A: Asegurar existencia de las propiedades
        propiedades: dict[str, int] = {}
        for prop_name, summary in [("charge_grid", "Carga a red"),
                                   ("charge_gen",  "Carga a generador")]:
            result = conn.execute(
                text("SELECT property_id FROM t_property WHERE name = :name"),
                {"name": prop_name}
            )
            row = result.fetchone()
            if row:
                propiedades[prop_name] = row[0]
            else:
                max_id = conn.execute(
                    text("SELECT MAX(property_id) FROM t_property")
                ).scalar() or 0
                next_id = max_id + 1
                conn.execute(
                    text("""
                        INSERT INTO t_property (
                            property_id, collection_id, enum_id,
                            name, summary_name, unit_id,
                            is_period, lang_id
                        ) VALUES (
                            :property_id, :collection_id, :enum_id,
                            :name, :summary_name, :unit_id,
                            :is_period, :lang_id
                        )
                    """),
                    {
                        "property_id": next_id,
                        "collection_id": 80,
                        "enum_id": 8,
                        "name": prop_name,
                        "summary_name": summary,
                        "unit_id": 1,
                        "is_period": 1,
                        "lang_id": 61
                    }
                )
                propiedades[prop_name] = next_id
    
        # B: Insertar datos en t_key y t_data_0
        for row in df_pd.itertuples(index=False):
            dims = {
                "membership_id":  int(row.membership_id),
                "model_id":       int(row.model_id),
                "phase_id":       int(row.phase_id),
                "period_type_id": int(row.period_type_id),
                "band_id":        int(row.band_id),
                "sample_id":      int(row.sample_id),
                "timeslice_id":   int(row.timeslice_id),
            }
            period_id = int(row.period_id)
    
            for prop in ("charge_grid", "charge_gen"):
                prop_id = propiedades[prop]
                valor = float(getattr(row, prop))
    
                params = {**dims, "property_id": prop_id}
                key_res = conn.execute(
                    text("""
                        SELECT key_id FROM t_key
                        WHERE membership_id = :membership_id
                          AND model_id        = :model_id
                          AND phase_id        = :phase_id
                          AND property_id     = :property_id
                          AND period_type_id  = :period_type_id
                          AND band_id         = :band_id
                          AND sample_id       = :sample_id
                          AND timeslice_id    = :timeslice_id
                    """),
                    params
                )
                existing = key_res.fetchone()
                if existing:
                    key_id = existing[0]
                else:
                    conn.execute(
                        text("""
                            INSERT INTO t_key (
                                membership_id, model_id, phase_id,
                                property_id, period_type_id, band_id,
                                sample_id, timeslice_id
                            ) VALUES (
                                :membership_id, :model_id, :phase_id,
                                :property_id, :period_type_id, :band_id,
                                :sample_id, :timeslice_id
                            )
                        """),
                        params
                    )
                    key_id = conn.execute(text("SELECT @@IDENTITY")).scalar()
    
                # INSERT corregido con corchetes en Access
                conn.execute(
                    text("""
                        INSERT INTO [t_data_0] ([key_id], [period_id], [value])
                        VALUES (:key_id, :period_id, :value)
                    """),
                    {"key_id": key_id, "period_id": period_id, "value": valor}
                )

    return new_db_path


###############################################################################
######################### Ejecución del código ################################
###############################################################################

def main():
    # 1) Leer carpeta base desde argumento
    if len(sys.argv) < 2:
        print("Uso: BESS_access.py <ruta_de_carpeta_con_BD>")
        sys.exit(1)
    base_dir = Path(sys.argv[1])

    # 2) Construir rutas relativas dentro de esa carpeta
    ruta_base_datos = (base_dir
                        / "Model Test15d Solution.accdb"
                        )
    
    ruta_bess = Path(r"R:\Aplicaciones\BESS\Read_bess\Bess_v0")
    ruta_excel = ruta_bess / "Diccionario_App_BESS.xlsx"
    
    # 3) carpeta real donde vive este script
    SRC_DIR = Path(__file__).parent                    # <<–– clave

    # 4) rutas absolutas a Excel y consultas SQL
    ruta_sql_carga_baterias = SRC_DIR / "sql" / "carga_baterias.sql"
    ruta_sql_generacion     = SRC_DIR / "sql" / "generacion.sql"
    ruta_sql_transmision    = SRC_DIR / "sql" / "transmision.sql"
    
    # --- DEBUG rutas -------------------------------------------------
    for etiqueta, ruta in [
        ("base_dir",          base_dir),
        ("BD  original",      ruta_base_datos),
        ("Excel BESS",        ruta_excel),
        ("SQL baterías",      ruta_sql_carga_baterias),
        ("SQL generación",    ruta_sql_generacion),
        ("SQL transmisión",   ruta_sql_transmision),
    ]:
        print(f"{etiqueta:<15}: {ruta}  | existe? {ruta.exists()}")
    print("-" * 60)


    # 3) Resto de tu lógica:
    df_baterias_sql, df_generacion_sql, df_transmision_sql = lector(
        db_path=ruta_base_datos,
        ruta_sql_carga_baterias = ruta_sql_carga_baterias,
        ruta_sql_generacion     = ruta_sql_generacion,
        ruta_sql_transmision    = ruta_sql_transmision
    )
    df_bess = leer_excel_a_polars(ruta_excel=ruta_excel)
    df_final = calculo_carga_bess(
        df_bess=df_bess,
        df_baterias=df_baterias_sql,
        df_generacion=df_generacion_sql,
        df_transmision=df_transmision_sql
    )
    
    cols_dim = ["membership_id", "model_id", "phase_id", "period_type_id",
                "band_id", "sample_id", "timeslice_id"]
    
    # quitamos todas las filas donde falte cualquiera de esos campos
    df_final = df_final.drop_nulls(cols_dim)
    
    # df_pandas = df_final.to_pandas()
    
    nueva_bd = polars2access(df_final, ruta_base_datos, 
                             "Model Test15d Solution_BESS")
    print(f"Copia de BD creada en: {nueva_bd}")
    
    ###########################################################################
    ################## QUITAR CUANDO TODO FUNCIONE DE PANA ####################
    # # 4) Ejecutar consulta de revisión BESS y volcar a CSV
    
    # ruta_sql_revision_1 = Path("sql")/ "Consulta_revision_BESS_1.sql"
    # sql_revision_1 = leer_consulta_sql(ruta_sql_revision_1)
    # df_revision_1 = ejecutar_consulta_y_convertir_a_polars(nueva_bd, 
    #                                                        sql_revision_1)
    # ruta_csv_revision_1 = base_dir / "Consulta_revision_BESS_1.csv"
    # df_revision_1.write_csv(ruta_csv_revision_1)
    # print(f"Consulta de revisión exportada a: {ruta_csv_revision_1}")
    
    
    
    # ruta_sql_revision_2 = Path("sql") / "Consulta_revision_BESS_2.sql"
    # sql_revision_2 = leer_consulta_sql(ruta_sql_revision_2)
    # df_revision_2 = ejecutar_consulta_y_convertir_a_polars(nueva_bd, 
    #                                                        sql_revision_2)
    # ruta_csv_revision_2 = base_dir / "Consulta_revision_BESS_2.csv"
    # df_revision_2.write_csv(ruta_csv_revision_2)
    # print(f"Consulta de revisión exportada a: {ruta_csv_revision_2}")
    
    
    
    # df_revision_3 = df_final[["Nombre_bateria", "Central Renovable Asociada", 
    #                           "Línea_bateria", "Tipo de BESS", "period_id", 
    #                           "Inyeccion_Generador", "Flujo_Linea", 
    #                            "Carga_bateria", "charge_gen", "charge_grid"]]
    # ruta_csv_revision_3 = base_dir / "Consulta_revision_BESS_3.csv"
    # df_revision_3.write_csv(ruta_csv_revision_3)
    # print(f"Consulta de revisión exportada a: {ruta_csv_revision_3}")
    
if __name__ == "__main__":
    main()