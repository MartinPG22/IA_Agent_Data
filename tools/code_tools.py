"""
🐍 Herramientas para generación y ejecución de código Python con seguridad mejorada
"""
from langchain.tools import tool
import io
from contextlib import redirect_stdout, redirect_stderr
import pandas as pd
import numpy as np
from pathlib import Path
import threading
import tempfile
import subprocess
import os

# Instancia global del ejecutor con directorios permitidos
from config import PROJECT_ROOT, DEFAULT_OUTPUT_DIR
max_attempts = 3

def get_load_code(file_path: str) -> str:
    # Usar ruta dinámica basada en PROJECT_ROOT
    datos_dir = os.path.join(PROJECT_ROOT, "datos")
    file_path_abs = os.path.abspath(file_path)
    if not file_path_abs.startswith(datos_dir):
        raise ValueError(f"El archivo debe estar dentro de {datos_dir} para ejecutarse.")
    rel_path = os.path.relpath(file_path_abs, datos_dir)
    docker_path = f"/data/{rel_path.replace(os.sep, '/')}"
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.csv':
        return (
            f"import pandas as pd\nimport numpy as np\n"
            f"df = pd.read_csv(r'{docker_path}')\n"
            f"df.columns = df.columns.str.strip()\n"
        )
    elif ext in ['.json', '.jsonl']:
        return (
            f"import pandas as pd\nimport numpy as np\n"
            f"df = pd.read_json(r'{docker_path}')\n"
            f"df.columns = df.columns.str.strip()\n"
        )
    elif ext in ['.xlsx', '.xls']:
        return (
            f"import pandas as pd\nimport numpy as np\n"
            f"df = pd.read_excel(r'{docker_path}')\n"
            f"df.columns = df.columns.str.strip()\n"
        )
    else:
        return "# Formato no soportado\n"
    

def run_python_in_docker(code: str, timeout: int = 15) -> dict:
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
        f.write(code)
        temp_file = f.name

    datos_dir = os.path.join(PROJECT_ROOT, "datos")
    try:
        cmd = [
            "docker", "run", "--rm",
            "-v", f"{os.path.abspath(temp_file)}:/code/script.py",
            "-v", f"{datos_dir}:/data",
            "--memory=256m", "--cpus=0.5", "--network", "none",
            "python-pandas", "python", "/code/script.py"
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else ""
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "output": "",
            "error": f"⏱️ Timeout: ejecución excedió {timeout} segundos"
        }
    except Exception as e:
        return {
            "success": False,
            "output": "",
            "error": str(e)
        }
    finally:
        try:
            os.unlink(temp_file)
        except:
            pass
@tool 
def generate_and_execute_code(operation_description: str) -> str:
    """
    Genera automáticamente código Python a partir de una descripción en lenguaje natural
    y lo ejecuta en un contenedor Docker para realizar operaciones complejas con DataFrames.

    Esta herramienta es ideal para:
    - Crear nuevas columnas calculadas: "crear columna 'beneficio' restando 'gastos' de 'ingresos'"
    - Transformaciones complejas: "convertir columna 'fecha' a datetime y extraer el mes en nueva columna 'mes'"
    - Filtros avanzados: "filtrar filas donde 'ventas' > 1000 y 'región' sea 'Norte'"
    - Cálculos estadísticos: "calcular promedio móvil de 7 días de la columna 'precio'"
    - Operaciones de agrupación: "agrupar por 'categoría' y sumar 'ventas'"

     IMPORTANTE: 
    - Requiere que haya un archivo cargado previamente 
    - El código generado modifica el DataFrame en memoria segura

    Args:
        operation_description: Descripción detallada de la operación a realizar.
                              Incluye nombres exactos de columnas y resultado esperado.
        
    Returns:
        Código generado, resultado de ejecución y estado del DataFrame
        
    Ejemplo:
        operation_description = "crear una columna 'precio_total' que multiplique 'precio_unitario' por 'cantidad'"
    """
    from .dataframe_tools import _global_data, _global_file_path

    if _global_data is None or _global_file_path is None:
        return " No hay archivo cargado. Usa load_file() primero para cargar datos."
    
    df_info = f"""DataFrame actual:
- Filas: {len(_global_data)}
- Columnas: {list(_global_data.columns)}
- Tipos de datos: {_global_data.dtypes.to_dict()}
- Primeras 3 filas:
{_global_data.head(3).to_string()}
"""
    from langchain_ollama import ChatOllama
    #llm = ChatOllama(model="qwen3:8b", temperature=0.2)
    llm = ChatOllama(model="qwen2.5-coder:7b", temperature=0.2)
    output_path = "/data/output/modified_data.csv"

    prompt_base = f"""Genera código Python para realizar la siguiente operación en un DataFrame de pandas:

OPERACIÓN SOLICITADA:
{operation_description}

CONTEXTO DEL DATAFRAME:
{df_info}

INSTRUCCIONES CRÍTICAS DE SEGURIDAD:
1. NO uses imports - 'pd' y 'np' ya están disponibles en el contexto
2. El DataFrame 'df' YA ESTÁ CARGADO - trabaja directamente con él
3. NO uses: import, open(), eval(), exec(), __import__(), os, sys, subprocess
4. Para guardar: usa df.to_csv(r'{output_path}', index=False)
5. Para leer CSV adicionales: usa read_csv(r'ruta_completa')
6. Usa print() para mostrar confirmaciones
7. Sé conciso y directo - solo el código necesario

Genera SOLO el código Python ejecutable, sin imports ni explicaciones:"""
    
    last_error = None
    last_code = None

    for attempt in range(max_attempts):
        if attempt == 0:
            prompt = prompt_base
        else:
            prompt = (
                f"{prompt_base}\n\n"
                f"El código anterior produjo el siguiente error:\n{last_error}\n"
                f"Este fue el código generado:\n```python\n{last_code}\n```\n"
                "Corrige el código para evitar este error y vuelve a intentarlo."
            )

        response = llm.invoke(prompt)
        generated_code = response.content

        # Limpiar markdown si existe
        if "```python" in generated_code:
            generated_code = generated_code.split("```python")[1].split("```")[0].strip()
        elif "```" in generated_code:
            generated_code = generated_code.split("```")[1].split("```")[0].strip()

        load_code = get_load_code(str(_global_file_path))
        full_code = load_code + generated_code

        print(f"\n--- Intento {attempt+1}: Código enviado al Docker ---\n")
        print(full_code)
        print("\n--- Fin del código enviado ---\n")

        result = run_python_in_docker(full_code, timeout=20)

        if result["success"]:
            output = result["output"] or " Operación completada"
            return f""" Operación: {operation_description}

 Código ejecutado (Docker - seguro):
```python
{full_code}
```

 Resultado:
{output}


"""         
        else:
            print(f"\n--- Error en el intento {attempt+1} ---")
            print(result["error"])
            print("--- Fin del error ---\n")
            last_error = result['error']
            last_code = full_code

    # Si todos los intentos fallan
    return f""" Error al ejecutar el código generado tras {max_attempts} intentos

             Código ejecutado:
            ```python
            {last_code}
            ```

             Error (bloqueado por seguridad o error de ejecución):
            {last_error}

             Intenta:
            - Reformular la descripción de la operación
            - Verificar que los nombres de columnas sean correctos
            - El código generado puede haber intentado operaciones no permitidas
            """
            
   