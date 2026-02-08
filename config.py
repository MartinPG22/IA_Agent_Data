"""
⚙️ Configuración del Agent Loop
"""

# Configuración del modelo
import os


MODEL_NAME = "qwen3:8b"
MODEL_TEMPERATURE = 0.3

# Configuración de herramientas
MAX_DATA_ROWS_DISPLAY = 5

# Configuración del agente
USER_PREFERENCES = {
    "style": "técnico",
    "verbose": True
}

# Obtener la ruta raíz del proyecto (donde está config.py)
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# Configuración de rutas relativas al proyecto
DEFAULT_OUTPUT_DIR = os.path.join(PROJECT_ROOT, "datos", "output")  
DEFAULT_SPLIT_DIR = os.path.join(PROJECT_ROOT, "datos", "output", "split")  

DEFAULT_OUTPUT_FILENAME = "csv_modificado.csv"