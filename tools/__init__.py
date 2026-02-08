"""
 Módulo de herramientas
"""
from .dataframe_tools import (
    obtener_info_archivo,
    check_date_consistency,
    calcular_estadisticas,
    contar_valores_unicos,
    detect_invalid_dates,
    standardize_dates,
    update_global_data,
    _get_file_format_name,
    detect_date_columns, 
)
from .size_tools import (
    get_file_size,
    split_data,
    split_data_by_column, 
    split_data_by_size, 
    split_data_by_period_flexible
)
from .encoding_tools import (  
    detect_and_fix_encoding_outliers,
    compare_and_fix_encoding_outliers_auto_schema
)
from .code_tools import (  
    generate_and_execute_code,
)

def get_all_tools():
    """Retorna todas las herramientas con @tool"""
    return [
        obtener_info_archivo,
        calcular_estadisticas, 
        check_date_consistency,
        contar_valores_unicos,
        detect_invalid_dates,
        standardize_dates,
        detect_date_columns,
        get_file_size,
        split_data,
        split_data_by_size, 
        split_data_by_column, 
        detect_and_fix_encoding_outliers, 
        generate_and_execute_code,
        split_data_by_period_flexible, 
        compare_and_fix_encoding_outliers_auto_schema

    ]

__all__ = [
    "get_all_tools",
    "obtener_info_archivo",
    "calcular_estadisticas",
    "contar_valores_unicos",
    "check_date_consistency",
    "detect_invalid_dates",
    "standardize_dates",
    "detect_date_columns",
    "update_global_data",
    "get_file_size",
    "split_data",
    "split_data_by_size", 
    "split_data_by_column", 
    "_get_file_format_name", 
    "detect_and_fix_encoding_outliers",
    "generate_and_execute_code",
    "split_data_by_period_flexible", 
    "compare_and_fix_encoding_outliers_auto_schema"
]