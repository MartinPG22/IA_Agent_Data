"""
 Herramientas para análisis y gestión de tamaño de archivos archivo 
"""
import os
import pandas as pd
from langchain.tools import tool
from typing import List, Optional
from config import DEFAULT_OUTPUT_DIR, PROJECT_ROOT

# IMPORTAR desde dataframe_tools (fuente única de verdad)
from . import dataframe_tools

def _format_size(size_bytes: int) -> str:
    """Convierte bytes a formato legible"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"


@tool
def get_file_size() -> str:
    """
    Obtiene el tamaño del archivo archivo cargado.
    
    Retorna información sobre:
    - Tamaño del archivo en disco (MB, GB)
    - Tamaño en memoria (DataFrame)
    - Número de filas y columnas
    - Tamaño promedio por fila
    
    Cuándo usar:
    - "¿cuál es el tamaño del CSV?"
    - "¿qué tan grande es el archivo?"
    - "¿cuánto pesa el CSV?"
    - "tamaño del archivo"
    """
    #  Acceder a las variables de dataframe_tools
    if dataframe_tools._global_data is None:
        return " No hay archivo cargado"
    
    df = dataframe_tools._global_data
    
    # Información básica del DataFrame (siempre disponible)
    num_rows = len(df)
    num_cols = len(df.columns)
    memory_usage = df.memory_usage(deep=True).sum()
    memory_readable = _format_size(memory_usage)
    
    # Intentar obtener información del archivo físico (si existe)
    file_exists = dataframe_tools._global_file_path and os.path.exists(dataframe_tools._global_file_path)
    
    if file_exists:
        # Tamaño del archivo en disco
        file_size_bytes = os.path.getsize(dataframe_tools._global_file_path)
        file_size_readable = _format_size(file_size_bytes)
        avg_row_size = file_size_bytes / num_rows if num_rows > 0 else 0
        avg_row_readable = _format_size(avg_row_size)
        
        output = f""" INFORMACIÓN DE TAMAÑO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Archivo: {os.path.basename(dataframe_tools._global_file_path)}
 Tamaño en disco: {file_size_readable}
 Tamaño en memoria: {memory_readable}

 Dimensiones:
   • Filas: {num_rows:,}
   • Columnas: {num_cols}
   • Tamaño promedio por fila: {avg_row_readable}

 Tip: Si el archivo es muy grande, puedes usar split_data() para dividirlo
"""
    else:
        # Solo información en memoria (archivo físico no disponible)
        file_name = os.path.basename(dataframe_tools._global_file_path) if dataframe_tools._global_file_path else "DataFrame en memoria"
        
        output = f""" INFORMACIÓN DE TAMAÑO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Origen: {file_name}
 Tamaño en memoria: {memory_readable}

 Dimensiones:
   • Filas: {num_rows:,}
   • Columnas: {num_cols}

 Nota: Archivo físico no disponible - solo info en memoria
"""
    
    return output

@tool
def split_data_by_column(columna: str, output_dir: str = "") -> str:
    """
    Divide el archivo en múltiples archivos según los valores únicos de una columna.
    
    Args:
        column: nombre de la columna por la que dividir
        output_dir: directorio donde guardar los archivos (opcional)
    
    Ejemplo:
        split_data_by_column("nombre_empresa")
    """
    # Acceder a las variables de dataframe_tools
    if dataframe_tools._global_data is None:
        return " No hay archivo cargado"
    
    df = dataframe_tools._global_data

    if columna not in df.columns:
        return f" La columna '{columna}' no existe en el archivo.\n\nColumnas disponibles: {', '.join(df.columns)}"

    # Determinar directorio de salida
    if not output_dir or output_dir.strip() == "":
        output_dir = DEFAULT_OUTPUT_DIR
    
    # Validar y crear directorio de salida
    try:
        os.makedirs(output_dir, exist_ok=True)
    except (OSError, FileNotFoundError, PermissionError) as e:
        return f" No se puede crear el directorio '{output_dir}': {str(e)}"

    base_name = "split"
    file_ext = ".csv"  # extensión por defecto
    if dataframe_tools._global_file_path:
        base_name = os.path.splitext(os.path.basename(dataframe_tools._global_file_path))[0]
        file_ext = os.path.splitext(dataframe_tools._global_file_path)[1]  # mantener extensión original

    unique_values = df[columna].dropna().unique()
    saved_files = []
    errors = []

    for val in unique_values:
        safe_val = str(val).replace(" ", "_").replace("/", "_").replace("\\", "_")
        file_name = f"{base_name}_{columna}_{safe_val}{file_ext}"
        file_path = os.path.join(output_dir, file_name)
        sub_df = df[df[columna] == val]
        try:
            # Usar save_archivo_helper para respetar el formato del archivo
            saved_path = dataframe_tools.save_archivo_helper(sub_df, file_path, file_type=dataframe_tools._global_file_type)
            if not str(saved_path).startswith(""):
                saved_files.append({
                    "name": file_name,
                    "path": file_path,
                    "rows": len(sub_df)
                })
            else:
                errors.append({"file": file_name, "error": saved_path})
        except Exception as e:
            errors.append({"file": file_name, "error": str(e)})

    if not saved_files:
        return " No se pudo crear ningún archivo"

    output = f" ARCHIVO DIVIDIDO POR VALORES ÚNICOS DE '{columna}':\n\n"
    output += f" Archivos creados: {len(saved_files)}\n"
    output += f" Directorio: {output_dir}\n\n"
    output += " ARCHIVOS GENERADOS:\n"
    output += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    for i, file_info in enumerate(saved_files, 1):
        output += f"{i}. {file_info['name']} • Filas: {file_info['rows']}\n   Ruta: {file_info['path']}\n"
    if errors:
        output += f"\n ERRORES ({len(errors)}):\n"
        for err in errors:
            output += f"   • {err['file']}: {err['error']}\n"
    output += f"\n El archivo original NO fue modificado"
    return output


@tool
def split_data(num_files: int = 2, rows_per_file: Optional[int] = None, output_dir: str = "") -> str:
    """
    Divide el archivo  en múltiples archivos más pequeños.
    
    Dos modos de operación:
    1. Por número de archivos: divide en N partes iguales
    2. Por filas: crea archivos con X filas cada uno
    
    Cuándo usar:
    - "divide el archivo  en 3 archivos"
    - "parte el archivo en archivos de 1000 filas"
    - "separa el archivo  en archivos más pequeños"
    
    Args:
        num_files: número de archivos a crear (si rows_per_file no está definido)
        rows_per_file: número de filas por archivo (tiene prioridad sobre num_files)
        output_dir: directorio donde guardar (vacío = usa DEFAULT_OUTPUT_DIR del config)
    
    Ejemplos:
    - split_data(num_files=3) → divide en 3 partes iguales
    - split_data(rows_per_file=1000) → archivos de 1000 filas
    """
    # Acceder a las variables de dataframe_tools
    if dataframe_tools._global_data is None:
        return " No hay archivo cargado"
    
    df = dataframe_tools._global_data
    total_rows = len(df)
    
    if total_rows == 0:
        return " El archivo está vacío"
    
    # Siempre usar DEFAULT_OUTPUT_DIR si no se especifica output_dir
    if not output_dir or output_dir.strip() == "":
        output_dir = DEFAULT_OUTPUT_DIR
    
    # Validar y crear directorio de salida
    try:
        os.makedirs(output_dir, exist_ok=True)
    except (OSError, FileNotFoundError, PermissionError) as e:
        return f" No se puede crear el directorio '{output_dir}': {str(e)}"
    
    # Nombre base del archivo y extensión
    base_name = "split"
    file_ext = ".csv"  # extensión por defecto
    if dataframe_tools._global_file_path:
        base_name = os.path.splitext(os.path.basename(dataframe_tools._global_file_path))[0]
        file_ext = os.path.splitext(dataframe_tools._global_file_path)[1]  # mantener extensión original
    
    # Calcular división
    if rows_per_file:
        # Modo: filas por archivo
        num_files = (total_rows + rows_per_file - 1) // rows_per_file
        chunk_size = rows_per_file
    else:
        # Modo: número de archivos
        if num_files < 1:
            return " num_files debe ser al menos 1"
        if num_files > total_rows:
            return f" No puedes crear {num_files} archivos con solo {total_rows} filas"
        chunk_size = (total_rows + num_files - 1) // num_files
    
    # Dividir y guardar
    saved_files = []
    errors = []
    
    for i in range(num_files):
        start_idx = i * chunk_size
        end_idx = min((i + 1) * chunk_size, total_rows)
        
        if start_idx >= total_rows:
            break
        
        chunk = df.iloc[start_idx:end_idx]
        
        # Nombre del archivo con extensión correcta
        file_name = f"{base_name}_part{i+1}_of_{num_files}{file_ext}"
        file_path = os.path.join(output_dir, file_name)
        saved = dataframe_tools.save_archivo_helper(chunk, file_path, file_type=dataframe_tools._global_file_type)
        if not str(saved).startswith(""):
            size = os.path.getsize(file_path)
            saved_files.append({
                "name": file_name,
                "path": file_path,
                "rows": len(chunk),
                "size": _format_size(size)
            })
        else:
            errors.append({"file": file_name, "error": saved})
    
    # Generar reporte
    if not saved_files:
        return " No se pudo crear ningún archivo"
    
    output = f" archivo  DIVIDIDO EXITOSAMENTE:\n\n"
    output += f" Archivo original: {total_rows:,} filas\n"
    output += f" Archivos creados: {len(saved_files)}\n"
    output += f" Directorio: {output_dir}\n\n"
    
    output += " ARCHIVOS GENERADOS:\n"
    output += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    
    for i, file_info in enumerate(saved_files, 1):
        output += f"{i}. {file_info['name']}\n"
        output += f"   • Filas: {file_info['rows']:,}\n"
        output += f"   • Tamaño: {file_info['size']}\n"
        output += f"   • Ruta: {file_info['path']}\n\n"
    
    if errors:
        output += f"\n ERRORES ({len(errors)}):\n"
        for err in errors:
            output += f"   • {err['file']}: {err['error']}\n"
    
    output += f"\n El archivo original NO fue modificado"
    
    return output


@tool
def estimate_split_size(num_files: int) -> str:
    """
    Estima el tamaño de los archivos resultantes si divides el archivo .
    
    Útil para planificar antes de ejecutar split_data().
    
    Cuándo usar:
    - "¿qué tamaño tendrían los archivos si lo divido en 5?"
    - "estima el tamaño si divido el archivo "
    - "calcula cuánto pesaría cada archivo dividido"
    
    Args:
        num_files: número de archivos en que dividirías el archivo 
    """
    #  Acceder a las variables de dataframe_tools
    if dataframe_tools._global_data is None:
        return " No hay archivo cargado"
    
    if dataframe_tools._global_file_path is None or not os.path.exists(dataframe_tools._global_file_path):
        return " No se puede estimar (ruta no disponible)"
    
    df = dataframe_tools._global_data
    total_rows = len(df)
    file_size_bytes = os.path.getsize(dataframe_tools._global_file_path)
    
    if num_files < 1:
        return " num_files debe ser al menos 1"
    
    if num_files > total_rows:
        return f" No puedes crear {num_files} archivos con solo {total_rows} filas"
    
    # Estimaciones
    rows_per_file = total_rows // num_files
    extra_rows = total_rows % num_files
    estimated_size_per_file = file_size_bytes / num_files
    
    output = f""" ESTIMACIÓN DE DIVISIÓN:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Archivo original:
   • Tamaño: {_format_size(file_size_bytes)}
   • Filas: {total_rows:,}

🔢 Si divides en {num_files} archivos:
   • Filas por archivo: ~{rows_per_file:,} (±1)
   • Tamaño estimado: ~{_format_size(estimated_size_per_file)} cada uno
   • {extra_rows} archivo(s) tendrán una fila adicional

 Usa split_data(num_files={num_files}) para ejecutar la división
"""
    
    return output


@tool
def split_data_by_size(target_size_mb: float, output_dir: str = "") -> str:
    """
    Divide el archivo  en archivos de un tamaño específico en MB.
    
    Calcula automáticamente cuántas filas caben en cada archivo para
    alcanzar el tamaño objetivo especificado.
    
    Cuándo usar:
    - "divide en archivos de 30 MB"
    - "separa en partes de 50 MB cada una"
    - "crea archivos de máximo 100 MB"
    
    Args:
        target_size_mb: tamaño objetivo en MB para cada archivo
        output_dir: directorio donde guardar (vacío = usa DEFAULT_OUTPUT_DIR)
    
    Ejemplos:
    - split_data_by_size(target_size_mb=30) → archivos de ~30 MB
    - split_data_by_size(target_size_mb=50) → archivos de ~50 MB
    """
    #  Acceder a las variables de dataframe_tools
    if dataframe_tools._global_data is None:
        return " No hay archivo cargado"
    
    if dataframe_tools._global_file_path is None or not os.path.exists(dataframe_tools._global_file_path):
        return " No se puede determinar el tamaño del archivo original"
    
    df = dataframe_tools._global_data
    total_rows = len(df)
    
    if total_rows == 0:
        return " El archivo está vacío"
    
    if target_size_mb <= 0:
        return " El tamaño objetivo debe ser mayor a 0 MB"
    
    # Calcular tamaño del archivo original
    file_size_bytes = os.path.getsize(dataframe_tools._global_file_path)
    file_size_mb = file_size_bytes / (1024 * 1024)
    target_size_bytes = target_size_mb * 1024 * 1024
    
    #  VALIDACIÓN TEMPRANA: Verificar si la división es matemáticamente posible
    # Si el archivo es más pequeño que el tamaño objetivo, no tiene sentido dividir
    if file_size_bytes < target_size_bytes:
        return f""" ERROR: DIVISIÓN IMPOSIBLE

 Situación:
   • Tamaño actual del archivo: {_format_size(file_size_bytes)} ({file_size_mb:.2f} MB)
   • Tamaño solicitado por archivo: {target_size_mb} MB
   • Filas totales: {total_rows:,}

 PROBLEMA:
   El archivo es MENOR que el tamaño objetivo solicitado.
   No es posible dividir un archivo pequeño en partes más grandes.

 El usuario debe decidir:
   • Cambiar a split_data(num_files=X) si quiere dividir por cantidad
   • Usar un tamaño menor en split_data_by_size()
   • Verificar si cargó el archivo correcto

 No se generó ningún archivo - operación cancelada."""
    
    # Determinar directorio de salida
    if not output_dir or output_dir.strip() == "":
        output_dir = DEFAULT_OUTPUT_DIR
    
    # Validar y crear directorio de salida
    try:
        os.makedirs(output_dir, exist_ok=True)
    except (OSError, FileNotFoundError, PermissionError) as e:
        return f" No se puede crear el directorio '{output_dir}': {str(e)}"
    
    # Nombre base del archivo y extensión
    base_name = "split"
    file_ext = ".csv"  # extensión por defecto
    if dataframe_tools._global_file_path:
        base_name = os.path.splitext(os.path.basename(dataframe_tools._global_file_path))[0]
        file_ext = os.path.splitext(dataframe_tools._global_file_path)[1]  # mantener extensión original
    
    #  NUEVA SOLUCIÓN: División dinámica con ajuste iterativo
    saved_files = []
    errors = []
    current_row = 0
    part_num = 1
    
    # Estimar tamaño del header usando save_archivo_helper
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix=file_ext) as tmp:
        tmp_path = tmp.name
    dataframe_tools.save_archivo_helper(df.head(0), tmp_path, file_type=dataframe_tools._global_file_type)
    header_size = os.path.getsize(tmp_path)
    os.unlink(tmp_path)
    
    # Calcular estimación inicial de filas por archivo
    data_size = file_size_bytes - header_size
    bytes_per_row = data_size / total_rows if total_rows > 0 else 0
    initial_rows_per_file = int((target_size_bytes - header_size) / bytes_per_row * 0.95)  # 95% para margen de seguridad
    
    if initial_rows_per_file < 1:
        return f" El tamaño objetivo ({target_size_mb} MB) es demasiado pequeño. Mínimo recomendado: {_format_size(header_size + bytes_per_row * 10)}"
    
    while current_row < total_rows:
        # Estimar número de filas para este chunk
        rows_estimate = min(initial_rows_per_file, total_rows - current_row)
        
        # Crear chunk inicial
        chunk = df.iloc[current_row:current_row + rows_estimate]
        
        # Guardar temporalmente para verificar tamaño
        temp_file_name = f"{base_name}_temp{file_ext}"
        temp_file_path = os.path.join(output_dir, temp_file_name)
        
        # Ajustar iterativamente hasta que el archivo quede bajo el límite
        while len(chunk) > 0:
            dataframe_tools.save_archivo_helper(chunk, temp_file_path, file_type=dataframe_tools._global_file_type)
            actual_size = os.path.getsize(temp_file_path)
            
            if actual_size <= target_size_bytes:
                #  El archivo cabe en el límite
                break
            else:
                #  Excede el límite, reducir filas
                # Calcular cuánto excede y reducir proporcionalmente
                excess_ratio = actual_size / target_size_bytes
                new_rows = int(len(chunk) / excess_ratio * 0.98)  # 98% para margen
                
                if new_rows >= len(chunk):
                    new_rows = len(chunk) - 1
                
                if new_rows < 1:
                    os.unlink(temp_file_path)
                    return f" No se puede ajustar el archivo al tamaño objetivo. Intenta con un tamaño mayor."
                
                chunk = df.iloc[current_row:current_row + new_rows]
        
        # Renombrar archivo temporal al nombre final
        final_file_name = f"{base_name}_part{part_num}{file_ext}"
        final_file_path = os.path.join(output_dir, final_file_name)
        
        try:
            if os.path.exists(final_file_path):
                os.remove(final_file_path)
            os.rename(temp_file_path, final_file_path)
            
            actual_size = os.path.getsize(final_file_path)
            saved_files.append({
                "name": final_file_name,
                "path": final_file_path,
                "rows": len(chunk),
                "size": _format_size(actual_size),
                "size_bytes": actual_size
            })
            
            current_row += len(chunk)
            part_num += 1
            
        except Exception as e:
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
            errors.append({"file": final_file_name, "error": str(e)})
            break
    
    # Generar reporte
    if not saved_files:
        return " No se pudo crear ningún archivo"
    
    # Calcular estadísticas
    avg_size = sum(f["size_bytes"] for f in saved_files) / len(saved_files)
    max_size = max(f["size_bytes"] for f in saved_files)
    min_size = min(f["size_bytes"] for f in saved_files)
    
    # Verificar que todos están bajo el límite
    over_limit = [f for f in saved_files if f["size_bytes"] > target_size_bytes]
    
    output = f" archivo  DIVIDIDO POR TAMAÑO (CON AJUSTE DINÁMICO):\n\n"
    output += f" Archivo original:\n"
    output += f"   • Tamaño: {_format_size(file_size_bytes)}\n"
    output += f"   • Filas: {total_rows:,}\n\n"
    output += f" Límite máximo: {target_size_mb} MB por archivo\n"
    output += f" Archivos creados: {len(saved_files)}\n"
    output += f" Tamaño promedio: {_format_size(avg_size)}\n"
    output += f" Tamaño mínimo: {_format_size(min_size)}\n"
    output += f" Tamaño máximo: {_format_size(max_size)}\n"
    
    if over_limit:
        output += f" ADVERTENCIA: {len(over_limit)} archivo(s) exceden el límite\n"
    else:
        output += f" Todos los archivos están bajo el límite de {target_size_mb} MB\n"
    
    output += f" Directorio: {output_dir}\n\n"
    
    output += " ARCHIVOS GENERADOS:\n"
    output += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    
    for i, file_info in enumerate(saved_files, 1):
        exceeded = " " if file_info["size_bytes"] > target_size_bytes else " "
        output += f"{i}. {exceeded}{file_info['name']}\n"
        output += f"   • Filas: {file_info['rows']:,}\n"
        output += f"   • Tamaño: {file_info['size']}\n"
        output += f"   • Ruta: {file_info['path']}\n\n"
    
    if errors:
        output += f"\n ERRORES ({len(errors)}):\n"
        for err in errors:
            output += f"   • {err['file']}: {err['error']}\n"
    
    output += f"\n El archivo original NO fue modificado"
    
    return output



@tool
def split_data_by_period_flexible(
    date_column: str,
    period: str,
    output_dir: str = "",
    min_rows: int = 1
) -> str:
    """
    Divide el archivo en archivos por ventanas consecutivas de X días/meses según una columna de fecha.
     
    Args:
        date_column: nombre de la columna con fechas
        period: periodo, por ejemplo "15D", "1M", "1.5M", "2M10D"
        output_dir: directorio donde guardar los archivos (opcional)
        min_rows: mínimo de filas para guardar un archivo (por defecto 1)

    Formatos soportados automáticamente:
        - ISO 8601: "2025-06-29T00:00:00.000Z"
        - Simple: "2025-06-29"
        - Europeo: "29-06-2025", "29/06/2025"
        - Americano: "06/29/2025"

    Ejemplo:
        split_data_by_period_flexible("fecha", "1M")
        split_data_by_period_flexible("fecha", "45D")
        split_data_by_period_flexible("fecha", "1.5M")
    """
    import re

    if dataframe_tools._global_data is None:
        return " No hay archivo cargado"

    # Trabajar con una copia para no modificar el DataFrame global
    df = dataframe_tools._global_data.copy()

    if date_column not in df.columns:
        return f" La columna '{date_column}' no existe en el archivo"

    #  GUARDAR FORMATO ORIGINAL antes de convertir
    original_dates = df[date_column].copy()

    # Convertir la columna a datetime con detección automática
    try:
        df[date_column] = df[date_column].astype(str).str.strip()
        # Detección automática de formato (incluye ISO 8601, europeo, americano, etc.)
        df[date_column] = pd.to_datetime(df[date_column], format='mixed', errors='coerce')
                
    except Exception as e:
        return f" Error al convertir fechas en la columna '{date_column}': {str(e)}"

    df = df.dropna(subset=[date_column])
    if df.empty:
        return " No hay fechas válidas en la columna (todas las fechas son NaN o el formato es incorrecto)"

    min_date = df[date_column].min()
    max_date = df[date_column].max()

    # Parsear el periodo flexible
    # Ejemplo: "1M", "1.5M", "2M10D", "15D"
    months = 0
    days = 0
    try:
        match_m = re.findall(r'(\d*\.?\d*)M', period)
        if match_m:
            months = float(match_m[0]) if match_m[0] else 0
        match_d = re.findall(r'(\d+)D', period)
        if match_d:
            days = int(match_d[0])
        # Si el periodo es solo días
        if months == 0 and days == 0:
            days = int(period)
    except Exception:
        return " Periodo no reconocido. Usa formato como '15D', '1M', '1.5M', '2M10D'"

    # Directorio de salida
    if not output_dir or output_dir.strip() == "":
        output_dir = DEFAULT_OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    base_name = "split"
    file_ext = ".csv"  # extensión por defecto
    if dataframe_tools._global_file_path:
        base_name = os.path.splitext(os.path.basename(dataframe_tools._global_file_path))[0]
        file_ext = os.path.splitext(dataframe_tools._global_file_path)[1]  # mantener extensión original

    saved_files = []
    period_start = min_date
    period_num = 1

    while period_start <= max_date:
        # Calcular el final del periodo
        period_end = period_start
        if months > 0:
            # Si es decimal, sumar meses y días
            whole_months = int(months)
            extra_days = int((months - whole_months) * 30)
            period_end += pd.DateOffset(months=whole_months)
            period_end += pd.Timedelta(days=extra_days)
        if days > 0:
            period_end += pd.Timedelta(days=days - 1)
        mask = (df[date_column] >= period_start) & (df[date_column] <= period_end)
        period_df = df.loc[mask].copy()

        if len(period_df) >= min_rows:
            #  RESTAURAR FORMATO ORIGINAL antes de guardar
            period_df[date_column] = original_dates.loc[period_df.index]
            
            file_name = f"{base_name}_{date_column}_{period_start.strftime('%Y%m%d')}_to_{period_end.strftime('%Y%m%d')}{file_ext}"
            file_path = os.path.join(output_dir, file_name)
            # Usar save_archivo_helper para respetar el formato del archivo
            saved_path = dataframe_tools.save_archivo_helper(period_df, file_path, file_type=dataframe_tools._global_file_type)
            if not str(saved_path).startswith(""):
                saved_files.append({
                    "name": file_name,
                    "path": file_path,
                    "rows": len(period_df),
                    "start": period_start.strftime('%Y-%m-%d'),
                    "end": period_end.strftime('%Y-%m-%d')
                })
        period_start = period_end + pd.Timedelta(days=1)
        period_num += 1

    if not saved_files:
        return " No se generó ningún archivo (no hay datos en los periodos)"

    output = f" ARCHIVOS DIVIDIDOS POR PERIODOS DE '{period}':\n\n"
    output += f"• Columna de fecha: {date_column}\n"
    output += f"• Periodos: {len(saved_files)}\n"
    output += f"• Directorio: {output_dir}\n\n"
    output += " ARCHIVOS GENERADOS:\n"
    output += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    for i, file_info in enumerate(saved_files, 1):
        output += f"{i}. {file_info['name']} • Filas: {file_info['rows']} • Periodo: {file_info['start']} a {file_info['end']}\n   Ruta: {file_info['path']}\n"
    output += f"\n El archivo original NO fue modificado"
    return output