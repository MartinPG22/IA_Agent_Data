"""
 Herramientas para trabajar con archivos archivo
"""
from collections import Counter
from langchain.tools import tool
from config import MAX_DATA_ROWS_DISPLAY, DEFAULT_OUTPUT_DIR, DEFAULT_OUTPUT_FILENAME
import pandas as pd
from dateutil import parser
import re 
from typing import Optional
import os

# Variables globales para compartir datos entre herramientas
_global_data = None
_global_file_path = None
_global_file_type = None  # 'archivo', 'json', 'excel'
_global_schema_path: Optional[str] = None


def update_global_data(data, file_path, schema_path: Optional[str] = None):
    """Actualiza las variables globales del archivo cargado"""
    global _global_data, _global_file_path, _global_schema_path, _global_file_type
    
    _global_data = data
    _global_file_path = file_path
    _global_schema_path = schema_path
    
    # Detectar tipo de archivo
    if file_path:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.csv':
            _global_file_type = 'csv'
        elif ext in ['.json', '.jsonl']:
            _global_file_type = 'json'
        elif ext in ['.xlsx', '.xls']:
            _global_file_type = 'excel'
        else:
            _global_file_type = 'unknown'
    
    # Mantener compatibilidad con código existente
    _global_data = data
    _global_file_path = file_path

def _get_file_format_name():
    """Retorna el nombre legible del formato de archivo"""
    if _global_file_type == 'csv':
        return 'csv'
    elif _global_file_type == 'json':
        return 'JSON'
    elif _global_file_type == 'excel':
        return 'Excel'
    return 'archivo'

############ Tools para análisis de dataset #####################


def _get_date_format_patterns():
    """Retorna los patrones de formato de fecha reutilizables"""
    return [
        #  ISO 8601 (formatos internacionales estándar)
        ("%Y-%m-%dT%H:%M:%S.%fZ", r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$"),
        ("%Y-%m-%dT%H:%M:%SZ", r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"),
        ("%Y-%m-%dT%H:%M:%S.%f", r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3,6}$"),
        ("%Y-%m-%dT%H:%M:%S", r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$"),
        
        # Formatos de solo fecha
        ("%Y-%m-%d", r"^\d{4}-\d{1,2}-\d{1,2}$"),
        ("%d/%m/%Y", r"^\d{1,2}/\d{1,2}/\d{4}$"),
        ("%m/%d/%Y", r"^\d{1,2}/\d{1,2}/\d{4}$"),
        ("%Y/%m/%d", r"^\d{4}/\d{1,2}/\d{1,2}$"),
        ("%d-%m-%Y", r"^\d{1,2}-\d{1,2}-\d{4}$"),
        ("%Y.%m.%d", r"^\d{4}\.\d{1,2}\.\d{1,2}$"),
        ("%d.%m.%Y", r"^\d{1,2}\.\d{1,2}\.\d{4}$"),
        
        # Formatos con hora y segundos
        ("%Y-%m-%d %H:%M:%S", r"^\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{2}:\d{2}"),
        ("%d/%m/%Y %H:%M:%S", r"^\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2}:\d{2}"),
        ("%m/%d/%Y %H:%M:%S", r"^\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2}:\d{2}"),
        ("%Y/%m/%d %H:%M:%S", r"^\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}:\d{2}"),
        
        # Formatos con hora (sin segundos)
        ("%Y-%m-%d %H:%M", r"^\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{2}$"),
        ("%d/%m/%Y %H:%M", r"^\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2}$"),
        ("%m/%d/%Y %H:%M", r"^\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}:\d{2}$"),
        
        # Formatos con nombres de mes
        ("%b %d, %Y", r"^\w{3}\s+\d{1,2},\s+\d{4}$"),
        ("%d %b %Y", r"^\d{1,2}\s+\w{3}\s+\d{4}$"),
        ("%B %d, %Y", r"^\w+\s+\d{1,2},\s+\d{4}$"),
        ("%d %B %Y", r"^\d{1,2}\s+\w+\s+\d{4}$"),
        
        # Formatos año corto (YY)
        ("%d/%m/%y", r"^\d{1,2}/\d{1,2}/\d{2}$"),
        ("%m/%d/%y", r"^\d{1,2}/\d{1,2}/\d{2}$"),
        ("%y-%m-%d", r"^\d{2}-\d{1,2}-\d{1,2}$"),
    ]


@tool
def obtener_info_archivo() -> str:
    """
    Obtiene información completa del archivo cargado.
    
    Retorna:
    - Número de filas y columnas
    - Nombres y tipos de datos de las columnas
    - Estadísticas descriptivas de columnas numéricas
    - Primeras filas de ejemplo
    
    Cuándo usar:
    - "¿qué columnas tiene el archivo?"
    - "muéstrame la estructura del archivo"
    - "información general del archivo"
    - "qué hay en el archivo"
    
     Para análisis de FECHAS específico, usa: detect_date_columns()
    """
    if _global_data is None:
        return " No hay ningún archivo cargado. Proporciona un archivo con file_path."
    
    df = _global_data
    
    # Información básica
    info = f""" INFORMACIÓN DEL ARCHIVO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 Ruta: {_global_file_path}
 Dimensiones: {len(df)} filas × {len(df.columns)} columnas

 COLUMNAS Y TIPOS:
"""
    
    for col in df.columns:
        info += f"  • {col}: {df[col].dtype}\n"
    
    # Estadísticas numéricas si existen
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    if numeric_cols:
        info += f"\n ESTADÍSTICAS (columnas numéricas):\n"
        for col in numeric_cols:
            info += f"  • {col}:\n"
            info += f"    - Media: {df[col].mean():.2f}\n"
            info += f"    - Min: {df[col].min():.2f}\n"
            info += f"    - Max: {df[col].max():.2f}\n"
    
    # Primeras filas
    info += f"""
 PRIMERAS {MAX_DATA_ROWS_DISPLAY} FILAS:
{df.head(MAX_DATA_ROWS_DISPLAY).to_string()}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
    return info

@tool
def calcular_estadisticas(columnas: str | list[str] = "all", columna: str = None) -> str:
    """
    Calcula estadísticas descriptivas de columnas numéricas.
    
    Args:
        columnas: nombres de columnas separadas por comas, una lista, o "all" para todas
                 Ejemplos: "Ingresos", "Ingresos, Gastos", ["Ingresos", "Gastos"], "all"
        columna: (alias de columnas) para compatibilidad cuando se calcula una sola columna
    
    Retorna:
        Estadísticas: promedio, suma, mínimo, máximo, desviación estándar
    
    Cuándo usar:
    - "calcula el promedio de Ingresos"
    - "estadísticas de todas las columnas numéricas"
    - "suma total de Gastos"
    """
    if _global_data is None:
        return " No hay archivo cargado"
    
    df = _global_data
    
    # 🔹 Compatibilidad: aceptar tanto 'columnas' como 'columna'
    # Si se pasa 'columna', usarla en lugar de 'columnas'
    if columna is not None:
        cols_input = columna
    else:
        cols_input = columnas
    
    # 🔹 Normalizar entrada: convertir a lista de strings
    if isinstance(cols_input, list):
        cols = [str(c).strip() for c in cols_input]
    elif isinstance(cols_input, str) and cols_input.strip().lower() == "all":
        cols = df.select_dtypes(include=['number']).columns.tolist()
    else:
        cols = [c.strip() for c in str(cols_input).split(",")]
    
    # Validar que existen
    missing = [c for c in cols if c not in df.columns]
    if missing:
        return f" Columna(s) no encontrada(s): {', '.join(missing)}\n\nColumnas disponibles: {', '.join(df.columns)}"
    
    # Filtrar solo las numéricas
    non_numeric = [c for c in cols if df[c].dtype not in ['int64', 'float64', 'int32', 'float32']]
    cols = [c for c in cols if df[c].dtype in ['int64', 'float64', 'int32', 'float32']]
    
    if not cols:
        non_numeric_str = ', '.join(non_numeric) if non_numeric else "todas"
        return f" Ninguna de las columnas especificadas es numérica: {non_numeric_str}"
    
    result = " ESTADÍSTICAS:\n\n"
    for col in cols:
        result += f"🔹 {col}:\n"
        result += f"  - Promedio: {df[col].mean():.2f}\n"
        result += f"  - Suma total: {df[col].sum():.2f}\n"
        result += f"  - Mínimo: {df[col].min():.2f}\n"
        result += f"  - Máximo: {df[col].max():.2f}\n"
        result += f"  - Desv. estándar: {df[col].std():.2f}\n\n"
    
    return result


@tool
def contar_valores_unicos(columna: str) -> str:
    """
    Cuenta valores únicos en una columna.
    
    Args:
        columna: nombre de la columna a analizar
    
    Retorna:
        Número de valores únicos y listado (si son pocos)
    
    Cuándo usar:
    - "cuántos países diferentes hay"
    - "valores únicos de la columna Sector"
    - "categorías de la columna Tipo"
    """
    if _global_data is None:
        return " No hay archivo cargado"
    
    df = _global_data
    
    if columna not in df.columns:
        return f" La columna '{columna}' no existe.\n\nColumnas disponibles: {', '.join(df.columns)}"
    
    unique_values = df[columna].unique()
    unique_count = len(unique_values)
    
    result = f" Valores únicos en '{columna}':\n\n"
    result += f"  • Total: {unique_count} valores diferentes\n"
    
    if unique_count <= 20:
        result += f"  • Valores:\n"
        for val in unique_values:
            count = (df[columna] == val).sum()
            result += f"    - {val}: {count} ocurrencias\n"
    else:
        result += f"\n Demasiados valores para listar (>{20})\n"
        result += f"  Primeros 10:\n"
        for val in unique_values[:10]:
            count = (df[columna] == val).sum()
            result += f"    - {val}: {count} ocurrencias\n"
    
    return result

# ==========================
# 🔹 HERRAMIENTAS DE FECHAS
# ==========================
@tool
def detect_date_columns(sample_size: int = 100) -> str:
    """
    Detecta automáticamente QUÉ columnas contienen fechas en el archivo.
    
    Analiza todas las columnas y reporta cuáles tienen datos de tipo fecha.
    
    Cuándo usar:
    - "¿qué columnas tienen fechas?"
    - "detecta columnas de fecha"
    - "cuáles son las fechas del archivo"
    - "encuentra columnas con fechas"
    
    Args:
        sample_size: Número de filas a analizar (default: 100)
    
    Retorna: Lista de columnas con fechas y sus características básicas
    """
    if _global_data is None:
        return " No hay archivo cargado"
    
    df = _global_data
    results = []
    
    format_patterns = _get_date_format_patterns()  #  USAR HELPER
    
    for col in df.columns:
        sample = df[col].dropna().astype(str).head(sample_size)
        if len(sample) == 0:
            continue
            
        # Validar que es una columna de fechas
        parsed = []
        for val in sample:
            try:
                dt = parser.parse(val, fuzzy=False)
                parsed.append(dt)
            except Exception:
                continue
        
        # Si menos del 60% son fechas válidas, omitir
        if len(sample) == 0 or len(parsed) / len(sample) < 0.6:
            continue
        
        # Detectar formatos
        formats = Counter()
        has_time = any(d.hour != 0 or d.minute != 0 or d.second != 0 for d in parsed)
        has_tz = any(d.tzinfo is not None for d in parsed)
        
        for v in sample[:50]:
            v_clean = str(v).strip()
            matched = False
            
            for fmt, pattern in format_patterns:  #  USAR PATRONES CENTRALIZADOS
                if re.match(pattern, v_clean):
                    try:
                        pd.to_datetime(v_clean, format=fmt, errors='raise')
                        formats[fmt] += 1
                        matched = True
                        break
                    except:
                        continue
            
            if not matched:
                try:
                    dt = parser.parse(v_clean, fuzzy=False)
                    if '/' in v_clean:
                        formats["formato mixto (/)"] += 1
                    elif '-' in v_clean:
                        formats["formato mixto (-)"] += 1
                    else:
                        formats["formato no estándar"] += 1
                except:
                    continue
        
        detected_formats = [f"{fmt} ({count})" for fmt, count in formats.most_common(3)]
        if not detected_formats:
            detected_formats = ["formato no detectado"]
        
        results.append({
            "columna": col,
            "formats": detected_formats,
            "has_time": has_time,
            "has_timezone": has_tz,
            "samples": sample.tolist()[:3],
            "validity": f"{len(parsed)}/{len(sample)}"
        })
    
    if not results:
        return " No se detectaron columnas con fechas en el archivo."
    
    output = " COLUMNAS DE FECHA DETECTADAS:\n\n"
    for r in results:
        output += f"🔹 **{r['columna']}**\n"
        output += f"   • Formatos: {', '.join(r['formats'])}\n"
        output += f"   • Hora: {'Sí' if r['has_time'] else 'No'}\n"
        output += f"   • Zona horaria: {'Sí' if r['has_timezone'] else 'No'}\n"
        output += f"   • Validez: {r['validity']}\n"
        output += f"   • Ejemplos: {', '.join(map(str, r['samples']))}\n\n"
    
    #output += f" Tip: Usa check_date_consistency(column='nombre') para verificar uniformidad\n"
    
    return output


@tool
def check_date_consistency(columnas: str | list[str] = None, columna: str = None) -> str:
    """
    Verifica si todas las fechas tienen el mismo formato en una o varias columnas.
    
    Detecta formatos mezclados y fechas inválidas.
    
     FLUJO RECOMENDADO:
    1. Si no conoces los nombres de las columnas, primero ejecuta detect_date_columns() para obtener nombres EXACTOS de columnas
    2. Luego usa esta herramienta con esos nombres
    
    Cuándo usar:
    - "¿las fechas tienen el mismo formato en Fecha?"
    - "verifica consistencia de fechas en Fecha y Fecha Adicional"
    - "hay formatos mezclados en fecha_compra?"
    
    Args:
        columnas: nombre EXACTO de columna(s). Puede ser:
                 - Un string: "Fecha"
                 - Un string con comas: "Fecha, Fecha Adicional"
                 - Una lista: ["Fecha", "Fecha Adicional"]
        columna: (alias de columnas) para compatibilidad cuando se analiza una sola columna
    
     IMPORTANTE:
    - NO uses "all" - debes especificar nombres de columnas
    - NO inventes nombres de columnas
    - Usa detect_date_columnas() primero si no conoces los nombres
    """
    if _global_data is None:
        return " No hay archivo cargado"
    
    df = _global_data
    
    # 🔹 Compatibilidad: aceptar tanto 'columnas' como 'columna'
    if columnas is None and columna is None:
        return " Debes especificar al menos una columna con 'columnas' o 'columna'"
    
    # Priorizar 'columnas', pero usar 'columna' si no se pasó 'columnas'
    cols_input = columnas if columnas is not None else columna
    
    # 🔹 Normalizar entrada: convertir a lista de strings
    if isinstance(cols_input, list):
        cols_to_check = [str(c).strip() for c in cols_input]
    else:
        cols_to_check = [c.strip() for c in str(cols_input).split(",")]
    
    # Validar que existen
    missing = [c for c in cols_to_check if c not in df.columns]
    if missing:
        return f""" Columna(s) no encontrada(s): {', '.join(missing)}

Columnas disponibles: {', '.join(df.columns)}

 Tip: Usa detect_date_columns() para ver qué columnas tienen fechas"""
    
    # 🔹 Analizar cada columna
    format_patterns = _get_date_format_patterns()
    results = []
    
    for column in cols_to_check:
        series = df[column].dropna().astype(str)
        
        if len(series) == 0:
            results.append({
                "column": column,
                "formats": Counter(),
                "invalid_count": 0,
                "invalid_rows": [],
                "valid_ratio": 0,
                "total_rows": 0,
                "is_empty": True
            })
            continue
        
        formats_detected = Counter()
        invalid_rows = []
        
        for i, val in enumerate(series):
            val_clean = val.strip()
            matched = False
            
            for fmt, pattern in format_patterns:
                if re.match(pattern, val_clean):
                    try:
                        pd.to_datetime(val_clean, format=fmt, errors='raise')
                        formats_detected[fmt] += 1
                        matched = True
                        break
                    except:
                        continue
            
            if not matched:
                # Intentar parsear con dateutil como fallback
                try:
                    parser.parse(val_clean, fuzzy=False)
                    formats_detected["formato no estándar"] += 1
                except:
                    invalid_rows.append(i)
        
        valid_ratio = (len(series) - len(invalid_rows)) / len(series) if len(series) > 0 else 0
        
        results.append({
            "column": column,
            "formats": formats_detected,
            "invalid_count": len(invalid_rows),
            "invalid_rows": invalid_rows[:5],
            "valid_ratio": valid_ratio,
            "total_rows": len(series),
            "is_empty": False
        })
    
    # 🔹 Formatear salida
    if len(results) == 1:
        # Salida para UNA columna (formato original)
        r = results[0]
        
        if r.get("is_empty"):
            return f" La columna '{r['column']}' está vacía (sin valores no-nulos)"
        
        output = f" Consistencia de '{r['column']}':\n\n"
        output += f" Formatos detectados: {len(r['formats'])}\n"
        
        if r['formats']:
            for fmt, count in r['formats'].items():
                output += f"   • {fmt}: {count} ocurrencias\n"
        else:
            output += "    No se detectaron formatos conocidos\n"
        
        output += f"\n Fechas inválidas: {r['invalid_count']}\n"
        output += f"✔️ Ratio de validez: {r['valid_ratio']*100:.1f}%\n"
        
        if r['invalid_rows']:
            output += f"\n Primeras filas con error: {r['invalid_rows']}"
    
    else:
        # Salida para MÚLTIPLES columnas
        output = f" ANÁLISIS DE CONSISTENCIA ({len(results)} columnas):\n"
        output += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        
        for r in results:
            if r.get("is_empty"):
                output += f"🔹 **{r['column']}**\n"
                output += f"    VACÍA (sin datos)\n\n"
                continue
            
            output += f"🔹 **{r['column']}**\n"
            output += f"   • Formatos diferentes: {len(r['formats'])}\n"
            
            if len(r['formats']) > 1:
                output += f"    INCONSISTENTE:\n"
                for fmt, count in r['formats'].most_common(3):
                    output += f"      • {fmt}: {count}x\n"
            elif len(r['formats']) == 1:
                main_fmt = list(r['formats'].keys())[0]
                output += f"    CONSISTENTE: {main_fmt}\n"
            else:
                output += f"    Sin formatos detectados\n"
            
            output += f"   • Validez: {r['valid_ratio']*100:.1f}% ({r['total_rows']-r['invalid_count']}/{r['total_rows']})\n"
            
            if r['invalid_rows']:
                output += f"   • Errores en filas: {r['invalid_rows']}\n"
            
            output += "\n"
        
        # Resumen general
        total_inconsistent = sum(1 for r in results if not r.get("is_empty") and len(r['formats']) > 1)
        if total_inconsistent > 0:
            output += f" {total_inconsistent} columna(s) con formatos mixtos\n"
        else:
            output += f" Todas las columnas tienen formato uniforme\n"
    
    return output


@tool
def detect_invalid_dates(columna: str) -> str:  
    """
    Detecta y lista fechas que no pueden ser parseadas.
    
    Cuándo usar:
    - "encuentra fechas inválidas"
    - "qué fechas están mal"
    - "errores en las fechas"
    
     FLUJO RECOMENDADO:
    1. Si no conoces los nombres de las columnas, primero ejecuta detect_date_columns() para obtener nombres EXACTOS de columnas
    2. Luego usa esta herramienta con esos nombres

    Args:
        columna: nombre de la columna a verificar
    """
    if _global_data is None:
        return " No hay archivo cargado"
    
    df = _global_data
    
    if columna not in df.columns:
        return f" La columna '{columna}' no existe.\n\nColumnas disponibles: {', '.join(df.columns)}"
    
    invalid = []
    for i, val in enumerate(df[columna].astype(str)):
        try:
            pd.to_datetime(val)
        except Exception:
            invalid.append({"row": i, "value": val})
    
    if not invalid:
        return f" Todas las fechas en '{columna}' son válidas."
    
    #  Formatear como STRING
    output = f" Fechas inválidas en '{columna}':\n\n"
    output += f"Total: {len(invalid)} fechas con error\n\n"
    for item in invalid[:10]:  # Solo primeras 10
        output += f"  • Fila {item['row']}: '{item['value']}'\n"
    
    if len(invalid) > 10:
        output += f"\n... y {len(invalid) - 10} más."
    
    return output



############ Tools para cambios en dataset #####################


@tool
def standardize_dates(columnas: str | list[str] = None, columna: str = None, target_format: str = "%Y-%m-%d", save_as: str = "") -> str:
    
    """
    Estandariza todas las fechas de una o varias columnas a un formato uniforme.
    Args:
        columnas: lista de nombres de columnas a estandarizar
        columna: (alias de columnas) para compatibilidad cuando se estandariza una sola columna
        target_format: formato objetivo
        save_as: ruta del archivo de salida (opcional)

    cuándo usar:
    - "uniformiza el formato de fechas en Fecha"
    - "convierte las fechas a formato YYYY-MM-DD"
    - "normaliza las fechas en Fecha y Fecha Adicional"
    
     FLUJO RECOMENDADO:
    1. Si no conoces los nombres de las columnas, primero ejecuta detect_date_columns() para obtener nombres EXACTOS de columnas
    2. Luego usa esta herramienta con esos nombres
    """
    if _global_data is None:
        return " No hay archivo cargado"
    
    df = _global_data.copy()  #  Trabajar con copia
    
    # 🔹 Compatibilidad: aceptar tanto 'columnas' como 'columna'
    if columnas is None and columna is None:
        return " Debes especificar al menos una columna con 'columnas' o 'columna'"
    
    # Priorizar 'columnas', pero usar 'columna' si no se pasó 'columnas'
    cols_input = columnas if columnas is not None else columna
    
    # 🔹 Normalizar entrada: convertir a lista de strings
    if isinstance(cols_input, list):
        cols_to_process = [str(c).strip() for c in cols_input]
    else:
        cols_to_process = [c.strip() for c in str(cols_input).split(",")]
    
    # Validar columnas
    not_found = [col for col in cols_to_process if col not in df.columns]
    if not_found:
        return f""" Columna(s) no encontrada(s): {', '.join(not_found)}

Columnas disponibles: {', '.join(df.columns)}"""
    
    # 🔹 Normalizar formato objetivo (convertir notación común a strftime)
    format_aliases = {
        "DD-MM-YYYY": "%d-%m-%Y",
        "DD/MM/YYYY": "%d/%m/%Y",
        "DD.MM.YYYY": "%d.%m.%Y",
        "MM-DD-YYYY": "%m-%d-%Y",
        "MM/DD/YYYY": "%m/%d/%Y",
        "MM.DD.YYYY": "%m.%d.%Y",
        "YYYY-MM-DD": "%Y-%m-%d",
        "YYYY/MM/DD": "%Y/%m/%d",
        "YYYY.MM.DD": "%Y.%m.%d",
        "DD-MM-YY": "%d-%m-%y",
        "DD/MM/YY": "%d/%m/%y",
        "MM-DD-YY": "%m-%d-%y",
        "MM/DD/YY": "%m/%d/%y",
    }
    
    original_format = target_format
    if target_format in format_aliases:
        target_format = format_aliases[target_format]
    
    # 🔹 Validar formato objetivo
    try:
        # Test con fecha ficticia
        from datetime import datetime
        test_date = datetime(2024, 1, 15, 14, 30, 0)
        test_date.strftime(target_format)
    except Exception as e:
        return f""" Formato '{original_format}' inválido: {e}

 Formatos aceptados:
   NOTACIÓN COMÚN:
   • "DD-MM-YYYY" o "DD/MM/YYYY" → 15-01-2024 o 15/01/2024
   • "MM-DD-YYYY" o "MM/DD/YYYY" → 01-15-2024 o 01/15/2024
   • "YYYY-MM-DD" o "YYYY/MM/DD" → 2024-01-15 o 2024/01/15
   
   CÓDIGOS STRFTIME:
   • "%d-%m-%Y" → 15-01-2024
   • "%d/%m/%Y" → 15/01/2024
   • "%Y-%m-%d %H:%M:%S" → 2024-01-15 14:30:00

 Guía completa: https://strftime.org/"""
    
    report_lines = []
    total_rows = len(df)
    
    for column in cols_to_process:
        converted = []
        errors = []
        
        for i, val in enumerate(df[column].astype(str)):
            try:
                #  Inferir formato automáticamente
                dt = pd.to_datetime(val, errors='raise', infer_datetime_format=True)
                converted.append(dt.strftime(target_format))
            except Exception as e:
                errors.append({"row": i, "value": val, "error": str(e)[:50]})
                converted.append(val)  # Mantener valor original
        
        df[column] = converted
        success_ratio = (total_rows - len(errors)) / total_rows if total_rows > 0 else 0
        
        col_report = f" Estandarización de '{column}':\n"
        col_report += f"   Formato aplicado: {target_format}\n"
        col_report += f"   Éxito: {success_ratio*100:.1f}% ({total_rows - len(errors)}/{total_rows})\n"
        
        if errors:
            col_report += f"   Errores: {len(errors)}\n"
            col_report += f"   Primeros errores (mantuvieron valor original):\n"
            for err in errors[:3]:
                col_report += f"    • Fila {err['row']}: '{err['value']}' → {err['error']}\n"
        else:
            col_report += f"   Sin errores\n"
        
        col_report += f"   Columna '{column}' fue SOBREESCRITA\n"
        report_lines.append(col_report)
    
    # Actualizar datos globales
    update_global_data(df, _global_file_path)
    
    # Guardar archivo
    try:
        saved_path = save_archivo_helper(df, save_as, file_type=_global_file_type)
        saved = True
        save_error = None
    except Exception as e:
        saved = False
        save_error = str(e)
        saved_path = None
    
    # Generar reporte final
    output = "\n\n".join(report_lines) + "\n\n"
    if saved:
        output += f" Archivo guardado exitosamente:\n"
        output += f"   {saved_path}\n"
        output += f"   {len(df)} filas × {len(df.columns)} columnas\n"
        output += f"\n El archivo original NO fue modificado."
    else:
        output += f" ERROR al guardar: {save_error}"
    
    return output



def save_archivo_helper(df=None, output_path: str = "", file_type: str = None) -> str:
    """
    Guarda un DataFrame en el formato especificado.
    Si df es None, usa el global. Si output_path es vacío, usa la carpeta y nombre por defecto.
    """
    # Usa el DataFrame global si no se pasa uno
    if df is None:
        df = _global_data
    if df is None:
        return " No hay archivo cargado en memoria"
    
    # Carpeta de salida personalizada
    output_dir = DEFAULT_OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)
    
    # Si no se pasa output_path, genera uno por defecto
    if not output_path or output_path.strip() == "":
        if _global_file_path:
            base_name = os.path.basename(_global_file_path)
            name_without_ext, ext = os.path.splitext(base_name)
            output_path = os.path.join(output_dir, f"{name_without_ext}_modificado{ext}")
        else:
            output_path = os.path.join(output_dir, DEFAULT_OUTPUT_FILENAME)
    
    # Detecta el tipo de archivo si no se pasa
    if file_type is None:
        file_type = _global_file_type if _global_file_type else 'csv'
    
    try:
        if file_type == 'excel':
            df.to_excel(output_path, index=False)
        elif file_type == 'json':
            #  Usar json.dumps para evitar escape de barras (\/) pero mantener tipos numéricos
            import json
            records = df.to_dict(orient='records')
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(records, f, indent=2, ensure_ascii=False)
        else:  # CSV por defecto
            df.to_csv(output_path, index=False)
        return output_path
    except Exception as e:
        return f" Error al guardar: {e}"