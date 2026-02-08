# 📊 Carpeta de Datos

Esta carpeta contiene archivos CSV de ejemplo para probar el agent loop.

## Archivos disponibles:

- `ejemplo_empleados.csv`: Dataset de ejemplo con información de empleados (nombre, edad, salario, departamento, años de experiencia)

## Uso:

Puedes agregar tus propios archivos CSV aquí y usarlos con:

```python
from agents import run_agent

run_agent("¿Cuál es el promedio de salarios?", csv_path="datos/tu_archivo.csv")
```

## Formato recomendado:

Los CSV deben tener:
- Primera fila con nombres de columnas
- Datos separados por comas
- Codificación UTF-8
