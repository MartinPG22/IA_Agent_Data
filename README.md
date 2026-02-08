# 🤖 IA Agent Data - Procesador Inteligente de Datos

Agente de IA conversacional especializado en análisis y procesamiento de archivos de datos (CSV, JSON, Excel) utilizando LangChain y LangGraph. El agente ejecuta código Python de forma segura en contenedores Docker para realizar operaciones complejas sobre tus datos.

## 📋 Características Principales

### 🎯 Capacidades del Agente

- **Análisis Automático**: Obtén información estructural, estadísticas y resúmenes de tus datos
- **Procesamiento de Fechas**: Detección, validación, estandarización y corrección de formatos de fecha
- **División de Archivos**: Divide archivos grandes por cantidad, tamaño o periodos temporales
- **Detección de Outliers**: Identifica y corrige problemas de encoding en columnas específicas
- **Comparación con Schema**: Compara y corrige diferencias entre archivos usando mapeo automático
- **Generación de Código**: Ejecuta operaciones complejas mediante código Python generado automáticamente
- **Memoria Conversacional**: Mantiene contexto entre consultas para una experiencia fluida

### 🛠️ Herramientas Disponibles

####  Análisis General
- `obtener_info_archivo()` - Estructura completa del archivo (columnas, tipos, primeras filas)
- `calcular_estadisticas(columnas)` - Estadísticas descriptivas y cálculos
- `contar_valores_unicos(columna)` - Conteo de valores únicos por columna

#### 📅 Procesamiento de Fechas
- `detect_date_columns()` - Identifica automáticamente columnas con fechas
- `check_date_consistency(columnas)` - Verifica consistencia de formatos
- `detect_invalid_dates(columna)` - Encuentra fechas inválidas
- `standardize_dates(columnas, target_format)` - Estandariza formatos de fecha

#### 📦 Gestión de Tamaño
- `get_file_size()` - Obtiene el tamaño del archivo
- `split_data(num_files, rows_per_file)` - División por cantidad de archivos o filas
- `split_data_by_column(columna)` - División por valores de columna
- `split_data_by_size(target_size_mb)` - División por tamaño objetivo
- `split_data_by_period_flexible(date_column, period)` - División por periodos (días, semanas, meses)

#### 🔤 Encoding y Outliers
- `detect_and_fix_encoding_outliers(column)` - Detecta y corrige problemas de encoding
- `compare_and_fix_encoding_outliers_auto_schema()` - Comparación entre archivos con mapeo automático

#### 🐍 Ejecución de Código
- `generate_and_execute_code(operation_description)` - Genera y ejecuta código Python para operaciones avanzadas

## 🚀 Instalación

### Requisitos Previos

- Python 3.12+
- Docker (para ejecución segura de código)
- Ollama con modelo `qwen3:8b` (o cambiar en [config.py](config.py))

### Configuración de Ollama

1. Instala Ollama desde [https://ollama.ai](https://ollama.ai)
2. Descarga el modelo:
```bash
ollama pull qwen3:8b
```

### Configuración del Proyecto

1. **Clona o descarga el repositorio**

2. **Instala las dependencias de Python:**
```bash
pip install -r requirements.txt
```

3. **Construye la imagen de Docker para ejecución segura:**
```bash
docker build -t python-pandas .
```

## 📖 Uso

### Inicio Rápido

```bash
python main.py
```

### Flujo de Trabajo

1. **Carga un archivo** (opcional):
   - Ingresa la ruta a tu archivo CSV, JSON o Excel
   - Puedes usar rutas relativas: `datos/ejemplo_empleados.csv`
   - O presiona ENTER para hacer consultas generales sin archivo

2. **Configura schema** (opcional):
   - Si necesitas comparar/corregir datos entre archivos
   - Proporciona la ruta al archivo schema JSON
   - Por defecto: `tools/schema.json`

3. **Realiza consultas en lenguaje natural**:
   ```
   🤖 Tu pregunta: ¿Qué información tienes del archivo?
   🤖 Tu pregunta: ¿Cuál es el promedio de la columna ingresos?
   🤖 Tu pregunta: Estandariza las fechas a formato ISO
   🤖 Tu pregunta: Divide el archivo en partes de 100 filas cada una
   🤖 Tu pregunta: Detecta y corrige outliers de encoding en la columna nombre
   ```

### Ejemplos de Consultas

#### Análisis Básico
```
¿Qué columnas tiene el archivo?
Muéstrame las primeras filas
¿Cuántos registros hay?
```

#### Estadísticas
```
Calcula el promedio de ingresos
¿Cuál es la edad máxima y mínima?
Dame estadísticas de la columna ventas
```

#### Fechas
```
¿Qué columnas tienen fechas?
Estandariza las fechas a formato americano
Detecta fechas inválidas en la columna fecha_registro
Verifica la consistencia de formato en todas las fechas
```

#### División de Archivos
```
Divide el archivo en 5 partes
Divide por el valor de la columna departamento
Divide el archivo en partes de 10MB
Divide por mes usando la columna fecha
```

#### Operaciones Avanzadas
```
Crea una columna 'beneficio' restando 'gastos' de 'ingresos'
Filtra los registros donde edad > 30 y salario < 50000
Agrupa por departamento y calcula el promedio de salarios
```

### Comandos Especiales

- `salir`, `exit`, `quit` - Termina el programa
- `cambiar archivo`, `nuevo archivo` - Carga otro archivo

## ⚙️ Configuración

Edita [config.py](config.py) para personalizar:

```python
# Modelo de IA
MODEL_NAME = "qwen3:8b"          # Modelo de Ollama
MODEL_TEMPERATURE = 0.3           # Creatividad (0.0 - 1.0)

# Visualización
MAX_DATA_ROWS_DISPLAY = 5         # Filas a mostrar en vistas previas

# Rutas
DEFAULT_OUTPUT_DIR = "datos/output"     # Directorio de salida
DEFAULT_OUTPUT_FILENAME = "csv_modificado.csv"

# Preferencias del usuario
USER_PREFERENCES = {
    "style": "técnico",           # Estilo de respuestas
    "verbose": True                # Modo detallado
}
```

## 🏗️ Arquitectura

### Estructura del Proyecto

```
IA_Agent_Data/
├── main.py                 # Punto de entrada
├── config.py              # Configuración global
├── requirements.txt       # Dependencias Python
├── Dockerfile            # Contenedor para ejecución segura
├── agents/
│   ├── agent_loop.py     # Lógica del agente con LangGraph
│   └── state.py          # Definición del estado
├── prompts/
│   └── system_prompts.py # Prompts del sistema
├── tools/
│   ├── dataframe_tools.py    # Herramientas de análisis
│   ├── code_tools.py         # Generación y ejecución de código
│   ├── size_tools.py         # División de archivos
│   └── encoding_tools.py     # Detección de outliers
└── datos/
    ├── output/           # Archivos generados
    └── reales/          # Datos de producción
```

### Componentes Clave

1. **Agent Loop** ([agents/agent_loop.py](agents/agent_loop.py))
   - Implementado con LangGraph
   - Gestiona el flujo de conversación
   - Maneja memoria de corto plazo
   - Control de iteraciones y errores

2. **Tools** ([tools/](tools/))
   - Decoradas con `@tool` de LangChain
   - Ejecutan operaciones específicas sobre datos
   - Retornan resultados estructurados

3. **Ejecución Segura** ([tools/code_tools.py](tools/code_tools.py))
   - Código Python ejecutado en Docker
   - Límites de memoria (256MB) y CPU (0.5 cores)
   - Sin acceso a red
   - Timeout configurable

4. **State Management** ([agents/state.py](agents/state.py))
   - Estado tipado con TypedDict
   - Persistencia de contexto
   - Memoria conversacional

## 🔒 Seguridad

### Ejecución en Docker
Todo código generado se ejecuta en un contenedor Docker aislado con:
- **Recursos limitados**: 256MB RAM, 0.5 CPU cores
- **Sin red**: `--network none`
- **Timeout**: 15 segundos por defecto
- **Volúmenes limitados**: Solo acceso a directorios específicos

### Validación de Rutas
El código valida que solo se acceda a archivos dentro del directorio `datos/`.


##  Formatos Soportados

- **CSV**: Archivos separados por comas
- **JSON/JSONL**: Archivos JSON línea por línea
- **Excel**: Archivos .xlsx y .xls

## 🔧 Solución de Problemas

### El agente no encuentra el archivo
- Verifica que la ruta sea correcta
- Ejemplo: `datos/ejemplo.csv`

### Docker no está corriendo
```bash
# Verifica que Docker esté activo
docker ps

# Reconstruye la imagen si es necesario
docker build -t python-pandas .
```

### Modelo de Ollama no disponible
```bash
# Verifica que Ollama esté corriendo
ollama list

# Descarga el modelo si falta
ollama pull qwen3:8b
```

### Iteración máxima alcanzada
El agente tiene un límite de 10 iteraciones totales. Si se alcanza:
- El estado se reinicia automáticamente
- Los datos del archivo se mantienen cargados
- Puedes continuar con nuevas consultas


## 📝 Licencia

Este proyecto es de uso educativo y personal.


- [LangChain](https://www.langchain.com/) - Framework para aplicaciones con LLM
- [LangGraph](https://langchain-ai.github.io/langgraph/) - Construcción de agentes con grafos
- [Ollama](https://ollama.ai/) - Ejecución local de modelos LLM
- [Pandas](https://pandas.pydata.org/) - Processing de datos

---

**¿Preguntas o problemas?** Abre un issue en el repositorio o consulta la documentación de las herramientas.
