"""
 Definición del estado del agente
"""
from typing import List, TypedDict, Optional
import pandas as pd


class AgentState(TypedDict):
    """Estado que se pasa entre nodos del grafo"""
    messages: List
    user_preferences: dict
    file_path: Optional[str]
    schema_path: Optional[str]  #  Agregar schema_path
    file_data: Optional[pd.DataFrame]
    iteration: int
    memory: str  #  Simple string con resultados concatenados
    skip_tools: bool