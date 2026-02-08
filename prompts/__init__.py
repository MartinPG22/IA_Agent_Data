"""
Módulo de prompts del sistema
"""
from .system_prompts import get_system_prompt, get_memory_evaluation_prompt, get_result_reader_prompt

__all__ = ["get_system_prompt", "get_memory_evaluation_prompt", "get_result_reader_prompt"]