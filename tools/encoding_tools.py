"""
🔤 Herramientas para detectar y corregir problemas de codificación
"""

from langchain.tools import tool
from . import dataframe_tools  
from difflib import get_close_matches
from langgraph.types import interrupt  # Add this import

# Detectar y corregir valores outliers en una columna debido a problemas de codificación
@tool
def detect_and_fix_encoding_outliers(columna: str, similarity: float = 0.85, min_freq: int = 2) -> str:
    """
    Detecta y corrige posibles errores de codificación en una columna usando unicamente el archivo ya cargado
    Arregla errores de codificación, valores mal escritos o variantes similares en una columna específica.
    Args:
        columna: nombre de la columna a analizar
        similarity: umbral de similitud para considerar variantes (0.0 a 1.0)
        min_freq: frecuencia mínima para considerar un valor como "correcto"
    """
    df = dataframe_tools._global_data
    if df is None:
        return " No hay archivo cargado"
    if columna not in df.columns:
        return f" La columna '{columna}' no existe en el archivo.\n\nColumnas disponibles: {', '.join(df.columns)}"

    vals = df[columna].dropna().astype(str)
    freq = vals.value_counts()
    common = freq[freq >= min_freq].index.tolist()
    outliers = freq[freq < min_freq].index.tolist()
    corrections = {}
    print("common: ",common)
    print("outliers: ",outliers)
    print("corrections: ",corrections)
    # Corregir outliers por similitud con los frecuentes
    for outlier in outliers:
        match = get_close_matches(outlier, common, n=1, cutoff=similarity)
        if match:
            corrections[outlier] = match[0]
    print("outliers: ",outliers)

    # Detectar variantes similares entre los valores frecuentes
    for i, val1 in enumerate(common):
        for val2 in common[i+1:]:
            if val1 != val2 and get_close_matches(val2, [val1], n=1, cutoff=similarity):
                # Sugerir corrección si uno es mucho más frecuente
                if freq[val1] > freq[val2]:
                    corrections[val2] = val1
                elif freq[val2] > freq[val1]:
                    corrections[val1] = val2
    print("corrections: ", corrections)
    # Aplicar correcciones
    df[columna] = df[columna].apply(lambda x: corrections.get(str(x), x))
    dataframe_tools.update_global_data(df, dataframe_tools._global_file_path)

    # Guardar archivo modificado
    saved_path = dataframe_tools.save_archivo_helper(df)
    
    output = f" DETECCIÓN Y CORRECCIÓN DE OUTLIERS EN '{columna}':\n"
    output += f"Valores frecuentes (base de referencia): {len(common)}\n"
    output += f"Valores corregidos: {len(corrections)}\n"
    if corrections:
        print(corrections)
        output += "Correcciones realizadas:\n"
        # Mostrar incorrecto → correcto
        for incorrecto, correcto in corrections.items():
            output += f"  • \"{incorrecto}\" → \"{correcto}\"\n"

    else:
        output += "No se detectaron outliers de codificación.\n"
    output += "\n Cambios aplicados en memoria. Usa una herramienta de guardado para exportar."
    return output

@tool
def compare_and_fix_encoding_outliers_auto_schema() -> str:
    """
    Compara y corrige valores outliers entre el archivo cargado y un archivo de referencia.
    Genera automáticamente un schema de mapeo si no existe uno previamente.
    
    Cuándo usar:
    - "compara con otro archivo y corrige diferencias"
    - "corrige outliers usando archivo de referencia"
    - "mapea y corrige valores entre archivos"
    """
    import pandas as pd
    from difflib import get_close_matches
    import os
    import json
    import numpy as np

    #  Obtener schema_path del estado global (o default)
    schema_path = dataframe_tools._global_schema_path or "tools/schema.json"
    similarity = 0.85        # Para comparar valores outliers
    rename_threshold = 0.70  # Para renombrar columnas (más flexible)
    min_freq = 2

    # --- Obtener archivo principal del global ---
    file_path_1 = dataframe_tools._global_file_path
    if file_path_1 is None:
        return " No hay archivo cargado. Carga un archivo primero."
    
    if not os.path.exists(file_path_1):
        return f" El archivo principal no existe: {file_path_1}"
    
    #  SOLICITAR EL ARCHIVO DE REFERENCIA
    response = interrupt({
        "action": "request_file",
        "message": " Por favor proporciona la ruta del archivo de referencia (csv, json, xlsx/xls):",
        "file_path_1": file_path_1
    })
    
    # Extraer file_path_2 de la respuesta
    file_path_2 = response.get("file_path_2", "")
    
    # Validar que no esté vacío
    if not file_path_2 or str(file_path_2).strip() == "":
        return " No se proporcionó una ruta válida del archivo de referencia."
    
    file_path_2 = str(file_path_2).strip()
    
    # Validar que el archivo existe
    if not os.path.exists(file_path_2):
        return f" El archivo de referencia no existe: {file_path_2}"

    # --- Cargar archivos ---
    def load_file(path):
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext == ".csv":
                return pd.read_csv(path)
            elif ext in [".xlsx", ".xls"]:
                return pd.read_excel(path)
            elif ext == ".json":
                return pd.read_json(path)
            else:
                return None
        except Exception as e:
            print(f"Error cargando {path}: {e}")
            return None

    df1 = load_file(file_path_1)
    df2 = load_file(file_path_2)
    
    if df1 is None:
        return f" Error al cargar archivo principal: {file_path_1}"
    if df2 is None:
        return f" Error al cargar archivo de referencia: {file_path_2}"

    #  --- FUNCIÓN PARA DETECTAR COLUMNAS DE TEXTO ---
    def is_text_column(series):
        """
        Determina si una columna es de texto (no numérica ni fecha).
        """
        # Eliminar nulos
        non_null = series.dropna()
        if len(non_null) == 0:
            return False
        
        # Intentar convertir a numérico
        try:
            pd.to_numeric(non_null, errors='raise')
            return False  # Es numérica
        except (ValueError, TypeError):
            pass
        
        # Intentar convertir a fecha
        try:
            pd.to_datetime(non_null, errors='raise')
            return False  # Es fecha
        except (ValueError, TypeError):
            pass
        
        # Si llegó aquí, es texto
        return True

    #  VERIFICAR SI EXISTE SCHEMA
    schema_auto = {}
    unmapped_cols = []
    mapping_confidence = {}
    schema_exists = False
    output_msg = ""
    
    if os.path.exists(schema_path):
        try:
            with open(schema_path, "r", encoding="utf-8") as f:
                schema_data = json.load(f)
            
            #  DETECTAR FORMATO DEL SCHEMA
            if "mapping" in schema_data:
                # Formato completo (generado por la tool)
                schema_auto = schema_data.get("mapping", {})
                mapping_confidence = schema_data.get("confidence", {})
                unmapped_cols = schema_data.get("unmapped", [])
                schema_exists = True
                output_msg = " Usando schema existente.\n\n"
            elif isinstance(schema_data, dict) and all(isinstance(v, str) for v in schema_data.values()):
                # Formato simple (manual del usuario)
                schema_auto = schema_data
                mapping_confidence = {k: " Manual (usuario)" for k in schema_auto.keys()}
                schema_exists = True
                output_msg = " Usando schema manual existente.\n\n"
        
        except Exception as e:
            # Error al cargar, generar nuevo
            output_msg = " Error al cargar schema existente. Generando nuevo...\n\n"
    
    #  GENERAR SCHEMA SI NO EXISTE
    if not schema_exists:
        output_msg = " No existe schema previo. Generando automáticamente...\n\n"
        schema_auto = {}
        unmapped_cols = []
        mapping_confidence = {}
        
        for col1 in df1.columns:
            #  FASE 1: Similitud de nombres (alta confianza)
            match = get_close_matches(col1, df2.columns, n=1, cutoff=0.85)
            if match:
                schema_auto[col1] = match[0]
                mapping_confidence[col1] = " Alta (nombre similar)"
                continue
            
            #  FASE 2: Similitud de valores (media confianza)
            vals1 = set(df1[col1].dropna().astype(str).unique())
            best_col = None
            best_score = 0
            
            for col2 in df2.columns:
                if col2 in schema_auto.values():
                    continue
                
                vals2 = set(df2[col2].dropna().astype(str).unique())
                score = len(vals1 & vals2) / max(1, len(vals1 | vals2))
                
                if score > best_score and score > 0.3:
                    best_score = score
                    best_col = col2
            
            if best_col:
                schema_auto[col1] = best_col
                mapping_confidence[col1] = f" Media (valores {best_score:.0%} similares)"
                continue
            
            #  FASE 3: Similitud de nombres relajada (baja confianza)
            match_relaxed = get_close_matches(col1, df2.columns, n=1, cutoff=0.60)
            if match_relaxed and match_relaxed[0] not in schema_auto.values():
                schema_auto[col1] = match_relaxed[0]
                mapping_confidence[col1] = " Baja (nombre poco similar)"
                continue
            
            unmapped_cols.append(col1)

        # Guardar schema con metadata
        schema_with_confidence = {
            "mapping": schema_auto,
            "confidence": mapping_confidence,
            "unmapped": unmapped_cols,
            "files": {
                "main": os.path.basename(file_path_1),
                "reference": os.path.basename(file_path_2)
            }
        }
        
        try:
            os.makedirs(os.path.dirname(schema_path), exist_ok=True)
            with open(schema_path, "w", encoding="utf-8") as f:
                json.dump(schema_with_confidence, f, indent=2, ensure_ascii=False)
            output_msg += f" Nuevo schema guardado en: {schema_path}\n\n"
        except Exception as e:
            return f" Error al guardar schema: {str(e)}"

    # --- Renombrar columnas según schema ---
    schema_inv = {v: k for k, v in schema_auto.items()}
    all_names = set(list(schema_auto.keys()) + list(schema_auto.values()))

    #  --- FUNCIÓN DE RENOMBRADO INTELIGENTE EN 3 ESTRATEGIAS ---
    def get_rename_map(cols):
        """
        Mapea nombres de columnas usando estrategias progresivas.
        
        Estrategias:
        1. Match exacto (prioridad máxima)
        2. Similitud alta 85% (confiable)
        3. Similitud relajada 70% (flexible, detecta "Paiss"→"Pais")
        """
        rename_map = {}
        for col in cols:
            #  ESTRATEGIA 1: Match exacto (prioridad alta)
            if col in all_names:
                rename_map[col] = schema_inv.get(col, col)
                continue
            
            #  ESTRATEGIA 2: Similitud alta (85%)
            match = get_close_matches(col, all_names, n=1, cutoff=0.85)
            if match:
                rename_map[col] = schema_inv.get(match[0], match[0])
                continue
            
            #  ESTRATEGIA 3: Similitud relajada (70%)
            match_relaxed = get_close_matches(col, all_names, n=1, cutoff=rename_threshold)
            if match_relaxed:
                rename_map[col] = schema_inv.get(match_relaxed[0], match_relaxed[0])
                continue
        
        return rename_map

    df1 = df1.rename(columns=get_rename_map(df1.columns))
    df2 = df2.rename(columns=get_rename_map(df2.columns))

    # --- Buscar columnas comunes ---
    common_cols = [col for col in df1.columns if col in df2.columns]
    
    if not common_cols:
        return " No hay columnas comunes entre los archivos."

    #  --- FILTRAR SOLO COLUMNAS DE TEXTO ---
    text_cols = [col for col in common_cols if is_text_column(df1[col]) and is_text_column(df2[col])]
    
    #  --- SALIDA MEJORADA ---
    output = " COMPARACIÓN ENTRE ARCHIVOS:\n"
    output += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    output += output_msg  # Mensaje sobre origen del schema
    output += f" Archivo principal: {os.path.basename(file_path_1)}\n"
    output += f" Archivo referencia: {os.path.basename(file_path_2)}\n\n"
    
    # Mostrar mapeo con niveles de confianza
    output += " Mapeo de columnas:\n"
    for col1, col2 in schema_auto.items():
        confidence = mapping_confidence.get(col1, " Desconocido")
        output += f"  • '{col1}' → '{col2}' {confidence}\n"
    output += "\n"
    
    # Mostrar columnas sin mapear
    if unmapped_cols:
        output += " Columnas sin mapear:\n"
        for col in unmapped_cols:
            sample_vals = df1[col].dropna().head(3).tolist()
            output += f"  • '{col}' (valores ejemplo: {sample_vals})\n"
        output += "\n Estas columnas no se compararán.\n\n"
    
    # Mostrar columnas que se omitirán (numéricas/fechas)
    skipped_cols = [col for col in common_cols if col not in text_cols]
    if skipped_cols:
        output += " Columnas omitidas (no son texto):\n"
        for col in skipped_cols:
            col_type = "numérica" if pd.api.types.is_numeric_dtype(df1[col]) else "fecha/otro"
            output += f"  • '{col}' ({col_type})\n"
        output += "\n"

    # --- Comparar y corregir outliers SOLO EN COLUMNAS DE TEXTO ---
    total_corrections = 0
    for col in text_cols:
        # Convertir a string y limpiar espacios
        vals1 = df1[col].dropna().astype(str).str.strip()
        vals2 = df2[col].dropna().astype(str).str.strip()
        
        # Obtener valores de referencia (frecuencia >= min_freq)
        freq2 = vals2.value_counts()
        common_ref = freq2[freq2 >= min_freq].index.tolist()
        
        #  INCLUIR TAMBIÉN VALORES CON FRECUENCIA 1 (todos los valores únicos)
        all_ref_values = vals2.unique().tolist()
        
        # Encontrar outliers en archivo principal
        outliers1 = vals1[~vals1.isin(all_ref_values)].unique().tolist()
        
        corrections = {}
        
        for outlier in outliers1:
            # Buscar coincidencia en TODOS los valores de referencia
            match = get_close_matches(outlier, all_ref_values, n=1, cutoff=similarity)
            if match:
                corrections[outlier] = match[0]
        
        if corrections:
            # Aplicar correcciones preservando el tipo original
            df1[col] = df1[col].astype(str).str.strip().apply(lambda x: corrections.get(x, x))
            total_corrections += len(corrections)
            
            output += f"\n Columna '{col}':\n"
            output += f"  Valores de referencia disponibles: {len(all_ref_values)}\n"
            output += f"  Outliers detectados: {len(outliers1)}\n"
            output += f"  Outliers corregidos: {len(corrections)}\n"
            output += "  Correcciones:\n"
            for incorrecto, correcto in corrections.items():
                # Contar ocurrencias
                count = (vals1 == incorrecto).sum()
                output += f"    • \"{incorrecto}\" → \"{correcto}\" ({count} ocurrencias)\n"

    if total_corrections == 0:
        output += "\n No se encontraron outliers para corregir.\n"
    else:
        # Guardar cambios
        dataframe_tools.update_global_data(df1, file_path_1)
        saved_path = dataframe_tools.save_archivo_helper(df1)
        output += f"\n Total de correcciones: {total_corrections}\n"
        output += f" Archivo guardado: {saved_path}\n"
    
    return output