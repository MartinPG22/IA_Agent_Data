"""
 Lógica del Agent Loop con LangGraph + Short-Term Memory
"""
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, ToolMessage, SystemMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
import pandas as pd
import os
from typing import Optional, List
import re

from .state import AgentState
from tools import get_all_tools
from tools.dataframe_tools import update_global_data 
from prompts.system_prompts import get_result_reader_prompt, get_system_prompt, get_memory_evaluation_prompt
from config import MODEL_NAME, MODEL_TEMPERATURE, USER_PREFERENCES
from tools.dataframe_tools import update_global_data
from langgraph.types import Command

# =====================================================
# Inicializar modelo y herramientas
# =====================================================
model = ChatOllama(model="qwen3:8b", temperature=MODEL_TEMPERATURE, verbose=True)
tools = get_all_tools()
model_with_tools = model.bind_tools(tools)

# MEMORY SAVER - Persiste el estado entre conversaciones
memory = MemorySaver()


# =====================================================
# Nodos del grafo
# =====================================================
def call_agent(state: AgentState) -> AgentState:
    """Invoca el modelo con las herramientas disponibles"""
    messages = state["messages"]
    current_iteration = state.get("iteration", 0) + 1 

    # DETECTAR SI ESTAMOS LEYENDO RESULTADO DE TOOL
    last_message = messages[-1]
    is_reading_tool_result = isinstance(last_message, ToolMessage)
    
    #  USAR PROMPT DIFERENTE SEGÚN CONTEXTO
    if is_reading_tool_result:
        # ROL 2: Lector de resultados
        print(f"\n [ROL] Leyendo resultado de herramienta")
        
         #  OBTENER LA CONSULTA ORIGINAL DEL USUARIO
        user_messages = [msg for msg in messages if isinstance(msg, HumanMessage)]
        original_query = user_messages[-1].content if user_messages else ""
        
        #  EXTRAER TODAS LAS HERRAMIENTAS EJECUTADAS EN ESTA CONSULTA
        # Buscar desde el último HumanMessage hacia adelante
        last_user_index = len(messages) - 1
        for i in range(len(messages) - 1, -1, -1):
            if isinstance(messages[i], HumanMessage):
                last_user_index = i
                break
        
        # Extraer todas las herramientas y sus resultados desde ese punto
        tools_executed = []
        for i in range(last_user_index + 1, len(messages)):
            msg = messages[i]
            # Si es AIMessage con tool_calls, guardar nombres
            if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                for tool_call in msg.tool_calls:
                    tools_executed.append({
                        'name': tool_call['name'],
                        'result': None  # Se llenará después
                    })
            # Si es ToolMessage, asociar resultado
            elif isinstance(msg, ToolMessage) and tools_executed:
                # Encontrar la herramienta sin resultado
                for tool_info in tools_executed:
                    if tool_info['result'] is None:
                        tool_info['result'] = msg.content[:300]  # Primeros 300 chars
                        break
        
        #  CONSTRUIR PROMPT SEGÚN CANTIDAD DE HERRAMIENTAS
        if len(tools_executed) > 1:
            # MÚLTIPLES HERRAMIENTAS
            tools_summary = "\n".join([
                f"{i+1}. {tool['name']}:\n   Resultado: {tool['result']}"
                for i, tool in enumerate(tools_executed)
            ])
            
            context_prompt = f"""Has ejecutado {len(tools_executed)} herramientas para esta consulta:

{tools_summary}

Pregunta del usuario: "{original_query}"

{get_result_reader_prompt()}

IMPORTANTE: Resume TODA la información de las {len(tools_executed)} herramientas en 3-5 frases.
NO omitas ninguna herramienta. NO ejecutes más herramientas."""
        
        else:
            # UNA SOLA HERRAMIENTA
            tool_name = tools_executed[0]['name'] if tools_executed else "unknown"
            
            context_prompt = f"""Herramienta ejecutada: {tool_name}
Pregunta del usuario: "{original_query}"

{get_result_reader_prompt()}

EJEMPLO PARA ESTA SITUACIÓN:
Usuario pregunta: "¿Qué columnas tiene el archivo?"
Tú ejecutaste: obtener_info_archivo()
Respuesta correcta: "El archivo tiene 6 columnas: [nombres]. Son 50 filas."

AHORA TÚ: Resume el resultado en 2-3 frases. NO ejecutes más herramientas."""

        messages_for_invoke = [
            SystemMessage(content=context_prompt)
        ] + [msg for msg in messages if not isinstance(msg, SystemMessage)]
    else:
        print(f"\n [ROL] Planificando herramientas")
        messages_for_invoke = messages

    print("messages:", messages_for_invoke)
    response = model_with_tools.invoke(messages_for_invoke)
    print("Response:", response)
    
     #  LIMPIAR THINKING TAGS del contenido
    if hasattr(response, "content") and response.content:
        content = response.content
        # Remover tags <think>...</think>
        import re
        content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
        content = content.strip()
        response.content = content
        
    #  IMPRIMIR RAZONAMIENTO DEL AGENTE (antes de tool calls)
    if hasattr(response, "content") and response.content and response.content.strip():
        print(f"\n{'─'*60}")
        print(f" [Iteración {current_iteration}] RAZONAMIENTO DEL AGENTE:")
        print(f"{'─'*60}")
        print(response.content)
        print(f"{'─'*60}\n")
    
    #  FORZAR UNA SOLA HERRAMIENTA POR ITERACIÓN
    if hasattr(response, "tool_calls") and response.tool_calls:
        if len(response.tool_calls) > 1:
            print(f"\n  ADVERTENCIA: El modelo intentó llamar {len(response.tool_calls)} herramientas")
            print(f"    Forzando ejecución de SOLO la primera herramienta\n")
            
            # Mantener solo la primera llamada
            response.tool_calls = [response.tool_calls[0]]
        
        # Imprimir llamadas a tools
        print(f"\n{'='*60}")
        print(f" [Iteración {current_iteration}] LLAMADAS A HERRAMIENTAS:")
        print(f"{'='*60}")
        for i, tool_call in enumerate(response.tool_calls, 1):
            print(f"\n Llamada #{i}:")
            print(f"     Herramienta: {tool_call['name']}")
            print(f"    Argumentos: {tool_call['args']}")
            print(f"    ID: {tool_call['id']}")
        print(f"{'='*60}\n")

    # Depuración: Verificar el contenido del mensaje generado
    print(f" DEBUG - Último mensaje generado por el agente:")
    print(f"Content: {getattr(response, 'content', 'Sin contenido')}")
    print(f"Tool Calls: {getattr(response, 'tool_calls', 'Sin herramientas')}")

    return {"messages": messages + [response],
            "iteration": current_iteration }

############################################################################


def evaluate_memory(state: AgentState) -> AgentState:
    """
     Evaluación minimalista: ¿Puedo responder con la memoria?
    """
    messages = state["messages"]
    memory = state.get("memory", "")
    
    # Obtener última consulta del usuario
    user_messages = [msg for msg in messages if isinstance(msg, HumanMessage)]
    if not user_messages or not memory:
        print(" [EVAL] Sin memoria previa, ejecutar herramientas\n")
        return {"skip_tools": False}
    
    last_user_query = user_messages[-1].content
    
    print(f"\n{'='*60}")
    print(f" [EVALUADOR] ¿Puedo responder con memoria?")
    print(f"{'='*60}")
    #  DEBUG: Ver qué memoria se está usando para evaluar
    print(f"\n MEMORIA DISPONIBLE PARA EVALUACIÓN ({len(memory)} chars):")
    print(f"{'─'*60}")
    print(memory)
    print(f"{'─'*60}")
    print(f"\n CONSULTA A EVALUAR: {last_user_query}\n")
    
    
    # Crear prompt simple
    eval_prompt = get_memory_evaluation_prompt(last_user_query, memory)
    
     #  DEBUG: Ver el prompt de evaluación
    print(f"\n PROMPT DE EVALUACIÓN:")
    print(f"{'─'*60}")
    print(eval_prompt)
    print(f"{'─'*60}\n")

    try:
        response = model.invoke([HumanMessage(content=eval_prompt)])
        answer = response.content.strip().upper()
        
        print(f"   Respuesta: {answer[:100]}")
        
        if "SI" in answer[:10]:  # Buscar "SI" en los primeros caracteres
            print(f"    Puedo responder con memoria")
            print(f"{'='*60}\n")
            
            # Generar respuesta basada en memoria
            response_prompt = f""" INFORMACIÓN GUARDADA:
                                {memory}

                                 PREGUNTA DEL USUARIO:
                                "{last_user_query}"

                                 INSTRUCCIONES:
                                1. Lee la información guardada arriba
                                2. Extrae SOLO los datos relevantes para la pregunta
                                3. Responde de forma directa y concisa
                                4. NO inventes información nueva
                                5. NO añadas preguntas adicionales al usuario

                                Tu respuesta:"""
            
            print(f"\n PROMPT DE RESPUESTA:")
            print(f"{'─'*60}")
            print(response_prompt)
            print(f"{'─'*60}\n")
            
            final_response = model.invoke([HumanMessage(content=response_prompt)])
            
            #  DEBUG: Ver respuesta antes de limpiar
            print(f"\n RESPUESTA GENERADA (antes de limpiar):")
            print(f"{'─'*60}")
            print(final_response.content)
            print(f"{'─'*60}\n")
            
            # Limpiar thinking tags
            content = re.sub(r'<think>.*?</think>', '', final_response.content, flags=re.DOTALL).strip()
            
            #  DEBUG: Ver respuesta después de limpiar
            print(f"\n RESPUESTA FINAL (después de limpiar):")
            print(f"{'─'*60}")
            print(content)
            print(f"{'─'*60}\n")
            return {
                "messages": messages + [AIMessage(content=content)],
                "skip_tools": True
            }
        else:
            print(f"     Necesito ejecutar herramientas")
            print(f"{'='*60}\n")
            return {"skip_tools": False}
    
    except Exception as e:
        print(f"  Error: {e}, ejecutando herramientas\n")
        return {"skip_tools": False}

###########################################################
def call_tools(state: AgentState) -> AgentState:
    """Ejecuta las herramientas solicitadas por el modelo y actualiza el estado"""

    #  Cargar el DataFrame solo cuando se necesite
    file_data = None
    file_path = state.get("file_path")
    if file_path:
        file_data = load_file(file_path)
    update_global_data(file_data, file_path)

    messages = state["messages"]
    last_message = messages[-1]
    memory = state.get("memory", "")
    
    # Obtener consulta del usuario
    user_messages = [msg for msg in messages if isinstance(msg, HumanMessage)]
    user_query = user_messages[-1].content if user_messages else ""
    
    tool_messages = []
    tool_results = []

    #  IMPRIMIR EJECUCIÓN DE CADA TOOL
    print(f"\n{'─'*60}")
    print(f"  EJECUTANDO HERRAMIENTAS...")
    print(f"{'─'*60}")

    for tool_call in last_message.tool_calls:
        tool = {tool.name: tool for tool in tools}[tool_call["name"]]
        
        print(f"\n▶  Ejecutando: {tool_call['name']}")
        print(f"   Con args: {tool_call['args']}")

        #  NO CAPTURAR EXCEPCIONES - dejar que interrupt() se propague
        # LangGraph lo manejará automáticamente
        result = tool.invoke(tool_call["args"])
        
        # Mostrar resultado truncado
        result_preview = str(result)[:200] + "..." if len(str(result)) > 200 else str(result)
        print(f"    Resultado: {result_preview}")
        
        # Crear un mensaje de herramienta con el resultado
        tool_messages.append(
            ToolMessage(content=str(result), tool_call_id=tool_call["id"])
        )
    
        #  Guardar en memoria simple
        tool_results.append(f"""
        Pregunta: {user_query}
        Herramienta: {tool_call['name']}
        Resultado: {str(result)[:500]}
        ---""")
        
    print(f"{'─'*60}\n")

    #  DEBUG: Ver qué se está guardando ANTES de actualizar
    print(f"\n{''*30}")
    print(f"DEBUG - GUARDANDO EN MEMORIA")
    print(f"{''*30}")
    print(f" Consulta del usuario: {user_query}")
    print(f" Herramienta ejecutada: {last_message.tool_calls[0]['name']}")
    print(f" Resultado (primeros 300 chars):\n{str(result)[:300]}")
    print(f"\n Memoria ANTES de actualizar ({len(memory)} chars):")
    print(f"{memory[:500] if memory else '(vacía)'}")
    print(f"{''*30}\n")
    
    # Concatenar a memoria existente (máximo últimas 3 interacciones)
    new_memory = "\n".join(tool_results)
    updated_memory = (memory + "\n" + new_memory).strip()
    
    # Mantener solo últimas 3 interacciones (aprox 1500 chars cada una)
    memory_parts = updated_memory.split("---")
    if len(memory_parts) > 3:
        updated_memory = "---".join(memory_parts[-3:])
    
    #  DEBUG: Ver memoria DESPUÉS de actualizar
    print(f"\n{''*30}")
    print(f"DEBUG - MEMORIA ACTUALIZADA")
    print(f"{''*30}")
    print(f" Nueva entrada guardada ({len(new_memory)} chars):")
    print(new_memory)
    print(f"\n Memoria COMPLETA después de actualizar ({len(updated_memory)} chars):")
    print(updated_memory)
    print(f"{''*30}\n")

    # Agregar los mensajes de herramientas al estado
    return {
        "messages": messages + tool_messages,
        "iteration": state.get("iteration", 0),
        "memory": updated_memory
    }

def finalize_memory(state: AgentState) -> AgentState:
    """
     Captura razonamiento del LLM y lo agrega a memoria
    """
    messages = state["messages"]
    memory = state.get("memory", "")
    
    #  DEBUG: Ver memoria ANTES de agregar razononing
    print(f"\n{''*30}")
    print(f"DEBUG - FINALIZANDO MEMORIA")
    print(f"{''*30}")
    print(f" Memoria ANTES de agregar razonamiento ({len(memory)} chars):")
    print(memory[:500] if memory else "(vacía)")

    # Buscar último razonamiento del agente
    ai_messages = [msg for msg in messages if isinstance(msg, AIMessage) and msg.content]
    
    if ai_messages:
        last_reasoning = ai_messages[-1].content
        
        # Agregar razonamiento a la última entrada
        memory_parts = memory.split("---")
        if memory_parts:
            memory_parts[-1] += f"\nRazonamiento: {last_reasoning[:300]}"
            updated_memory = "---".join(memory_parts)
            
            print(f"\n [MEMORIA] Guardado (+{len(last_reasoning)} chars)")
            print(f"   Total en memoria: {len(updated_memory)} caracteres")
            
            #  DEBUG: Ver memoria FINAL
            print(f"\n Memoria FINAL después de agregar razonamiento:")
            print(updated_memory)
            print(f"{''*30}\n")
            
            return {"memory": updated_memory}
    else:
        print(f"  No se encontró razononing del agente")
        print(f"{''*30}\n")

    return {"memory": memory}

# =====================================================
# Condición de enrutamiento
# =====================================================
def should_continue_from_agent(state: AgentState) -> str:
    """Decide si continuar usando herramientas o finalizar - SIMPLIFICADO"""
    
    # Si skip_tools está activado, finalizar
    if state.get("skip_tools", False):
        return "end"
    
    last_message = state["messages"][-1]
    
    # Si hay herramientas pendientes, ir a tools
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    
    # Si no, finalizar
    return "end"

def should_continue_from_memory(state: AgentState) -> str:
    """Decide si memory_eval ya respondió o necesita pasar al agente"""
    
    # Si skip_tools está activado, significa que memory_eval ya respondió
    if state.get("skip_tools", False):
        return "end"  #  Ir directo a END
    
    # Si no, necesita pasar al agente para procesar
    return "agent"

# =====================================================
# Construir el grafo
# =====================================================
def build_agent_graph():
    """Construye y compila el grafo del agent loop - SIMPLIFICADO según patrón oficial"""
    workflow = StateGraph(AgentState)
    
    #  SOLO 3 NODOS PRINCIPALES (como en el ejemplo oficial)
    workflow.add_node("memory_eval", evaluate_memory)  
    workflow.add_node("agent", call_agent)
    workflow.add_node("tools", call_tools)  # Las herramientas manejan interrupt() automáticamente
    
    # Entry point
    workflow.set_entry_point("memory_eval")
    
    #  Condicional desde memory_eval
    workflow.add_conditional_edges(
        "memory_eval",
        should_continue_from_memory,
        {
            "agent": "agent",  # Si necesita procesar
            "end": END  # Si ya respondió con memoria
        }
    )
    
    # Condicional desde agent
    workflow.add_conditional_edges(
        "agent",
        should_continue_from_agent,
        {
            "tools": "tools",
            "end": END
        }
    )
    
    #  DESPUÉS DE TOOLS, SIEMPRE VOLVER AL AGENTE (como en el ejemplo)
    workflow.add_edge("tools", "agent")
    
    # Compilar con checkpointer
    return workflow.compile(checkpointer=memory)



def load_file(file_path: str) -> Optional[pd.DataFrame]:
    """
    Carga un archivo CSV, JSON o Excel y retorna un DataFrame
    
    Args:
        file_path: Ruta al archivo
        
    Returns:
        DataFrame con los datos o None si hay error
    """
    if not os.path.exists(file_path):
        print(f" El archivo no existe: {file_path}")
        return None
    
    ext = os.path.splitext(file_path)[1].lower()
    
    try:
        if ext == '.csv':
            # Intentar codificaciones comunes en orden
            encodings = ['utf-8', 'latin-1', 'windows-1252', 'iso-8859-1', 'cp1252']
            
            df = None
            successful_encoding = None
            
            for encoding in encodings:
                try:
                    print(f" Intentando cargar archivo con codificación: {encoding}")
                    df = pd.read_csv(file_path, encoding=encoding)
                    successful_encoding = encoding
                    print(f" Archivo cargado con codificación: {encoding}")
                    break
                except UnicodeDecodeError:
                    continue
                except Exception as e:
                    # Otro tipo de error (no de codificación)
                    print(f" Error con {encoding}: {e}")
                    continue
            
            if df is None:
                print(f""" No se pudo decodificar el archivo con codificaciones comunes.

 Usa estas herramientas para diagnosticar:
   1. detect_file_encoding(file_path="{file_path}")
   2. convert_file_encoding(file_path="{file_path}", target_encoding="utf-8")
   3. Luego carga el archivo convertido
""")
                return None
            
            df.columns = df.columns.str.strip()
            
        elif ext in ['.json', '.jsonl']:
            try:
                df = pd.read_json(file_path)
            except:
                df = pd.read_json(file_path, lines=True)
            df.columns = df.columns.str.strip()
            print(f" JSON cargado correctamente")
            
        elif ext in ['.xlsx', '.xls']:
            df = pd.read_excel(file_path)
            df.columns = df.columns.str.strip()
            print(f" Excel cargado correctamente")
            
        else:
            print(f" Formato no soportado: {ext}")
            print(" Formatos válidos: .csv, .json, .jsonl, .xlsx, .xls")
            return None
        
        return df
        
    except Exception as e:
        print(f" Error al cargar archivo: {e}")
        return None


# =====================================================
#  GESTIÓN DE MEMORIA - Thread Management
# =====================================================
class ConversationMemory:
    """Gestiona la memoria de conversaciones del agente"""
    
    def __init__(self):
        self.threads = {}  # {thread_id: metadata}
    
    def create_thread(self, thread_id: str = None) -> str:
        """Crea un nuevo hilo de conversación"""
        if thread_id is None:
            import uuid
            thread_id = str(uuid.uuid4())
        
        self.threads[thread_id] = {
            "created_at": pd.Timestamp.now(),
            "message_count": 0
        }
        return thread_id
    
    def get_thread_history(self, thread_id: str, app) -> List:
        """Obtiene el historial de un hilo"""
        try:
            config = {"configurable": {"thread_id": thread_id}}
            state = app.get_state(config)
            return state.values.get("messages", [])
        except:
            return []
    
    def clear_thread(self, thread_id: str):
        """Limpia un hilo de conversación"""
        if thread_id in self.threads:
            del self.threads[thread_id]


# Instancia global de memoria
conversation_memory = ConversationMemory()


# =====================================================
# Función principal de ejecución CON MEMORIA
# =====================================================
def run_agent(
    user_input: str, 
    file_path: Optional[str] = None, 
    schema_path: Optional[str] = None,  
    verbose: bool = True, 
    debug: bool = False, 
    thread_id: Optional[str] = None,
    resume_value: Optional[dict] = None
):
    """
    Ejecuta el agent loop con memoria - SIMPLIFICADO según patrón oficial de LangGraph
    """
    
    # Crear o recuperar thread
    if thread_id is None:
        thread_id = conversation_memory.create_thread()
        print(f" Nuevo hilo de conversación: {thread_id[:8]}...")
    else:
        print(f" Continuando hilo: {thread_id[:8]}...")
    
    config = {"configurable": {"thread_id": thread_id}}
    app = build_agent_graph()

    #  PATRÓN OFICIAL: Si hay resume_value, usar Command(resume=...)
    if resume_value is not None:
        print(f"\n{'='*60}")
        print(f"  RESUMIENDO DESDE INTERRUPCIÓN")
        print(f"{'='*60}")
        print(f" Valor proporcionado: {resume_value}")
        print(f" Thread ID: {thread_id[:8]}...")
        print(f"{'='*60}\n")
        
        try:
            #  PATRÓN OFICIAL: Usar .invoke() con Command(resume=...)
            result = app.invoke(Command(resume=resume_value), config)
            
            # Verificar si hay nueva interrupción
            if "__interrupt__" in result:
                print(f"\n{''*30}")
                print(f"NUEVA INTERRUPCIÓN DETECTADA")
                print(f"Datos de interrupción: {result['__interrupt__']}")
                print(f"{''*30}\n")
                return result, thread_id, True
            
            # No hay interrupción, completado
            conversation_memory.threads[thread_id]["message_count"] += 1
            if verbose:
                print(f"\n Ejecución completada")
                print("="*60 + "\n")
            
            return result, thread_id, False
            
        except Exception as e:
            print(f" Error al resumir: {e}")
            import traceback
            traceback.print_exc()
            return None, thread_id, False

    #  FLUJO NORMAL: Primera ejecución (sin resume)
    
    # Recuperar memoria
    previous_state = None
    try:
        previous_state = app.get_state(config)
    except:
        pass
    
    memory = ""
    if previous_state and previous_state.values:
        memory = previous_state.values.get("memory", "")
    
    # Cargar archivo
    file_data = None
    if file_path:
        file_data = load_file(file_path)
        if file_data is None:
            return None, thread_id, False
        update_global_data(file_data, file_path, schema_path)  
        if verbose:
            file_type = os.path.splitext(file_path)[1].upper().replace('.', '')
            print(f" {file_type} cargado: {file_path} ({len(file_data)} filas, {len(file_data.columns)} columnas)\n")
            if schema_path:
                print(f" Schema configurado: {schema_path}\n")
    
    # Crear mensajes iniciales
    if not memory:
        system_message = SystemMessage(content=get_system_prompt(file_data))
        initial_messages = [system_message, HumanMessage(content=user_input)]
    else:
        initial_messages = [HumanMessage(content=user_input)]
    
    # Inicializar estado
    state = {
        "messages": initial_messages,
        "user_preferences": USER_PREFERENCES,
        "file_path": file_path,
        "schema_path": schema_path,  
        "file_data": None,
        "iteration": 0,
        "memory": memory,
        "skip_tools": False
    }
    
    if debug:
        print(f"\n{'='*60}")
        print(f" DEBUG - ESTADO INICIAL")
        print(f"{'='*60}")
        print(f"Thread ID: {thread_id}")
        print(f"Memoria: {len(memory)} caracteres")
        print(f"{'='*60}\n")

    if verbose:
        print(f" Usuario: {user_input}\n")
    
    try:
        #  PATRÓN OFICIAL: Usar .invoke() y verificar __interrupt__
        result = app.invoke(state, config)
        
        #  DETECTAR INTERRUPCIÓN (patrón oficial)
        if "__interrupt__" in result:
            print(f"\n{''*30}")
            print(f"EJECUCIÓN PAUSADA - Esperando input del usuario")
            print(f"{''*30}")
            
            # Extraer información de la interrupción
            interrupt_data = result["__interrupt__"][0]  # Primera interrupción
            if hasattr(interrupt_data, 'value'):
                interrupt_value = interrupt_data.value
                print(f" Datos de interrupción: {interrupt_value}")
                
                # Mostrar el mensaje al usuario
                if isinstance(interrupt_value, dict) and "message" in interrupt_value:
                    print(f"\n {interrupt_value['message']}\n")
            
            print(f"{' '*30}\n")
            
            return result, thread_id, True
        
        # No hay interrupción, completado
        conversation_memory.threads[thread_id]["message_count"] += 1
        
        if verbose:
            final_iteration = result.get("iteration", 0)
            print(f"\n Completado en {final_iteration} iteración(es)")
            print("="*50 + "\n")
        
        return result, thread_id, False
    
    except Exception as e:
        print(f" Error durante ejecución: {e}")
        import traceback
        traceback.print_exc()
        return None, thread_id, False

# =====================================================
#  UTILIDADES DE MEMORIA
# =====================================================
def show_conversation_history(thread_id: str, app=None):
    """Muestra el historial de una conversación"""
    if app is None:
        app = build_agent_graph()
    
    history = conversation_memory.get_thread_history(thread_id, app)
    
    print(f"\n{'='*60}")
    print(f" HISTORIAL DE CONVERSACIÓN (Thread: {thread_id[:8]}...)")
    print(f"{'='*60}\n")
    
    for i, msg in enumerate(history, 1):
        if isinstance(msg, SystemMessage):
            print(f"[{i}]  Sistema: {msg.content[:100]}...")
        elif isinstance(msg, HumanMessage):
            print(f"[{i}]  Usuario: {msg.content}")
        elif isinstance(msg, AIMessage):
            print(f"[{i}]  Asistente: {msg.content}")
        elif isinstance(msg, ToolMessage):
            print(f"[{i}]  Herramienta: {msg.content[:100]}...")
        print()
    
    print(f"{'='*60}\n")


def clear_conversation(thread_id: str):
    """Limpia una conversación específica"""
    conversation_memory.clear_thread(thread_id)
    print(f" Conversación {thread_id[:8]}... limpiada")


def list_conversations():
    """Lista todas las conversaciones activas"""
    print(f"\n{'='*60}")
    print(f" CONVERSACIONES ACTIVAS")
    print(f"{'='*60}\n")
    
    for thread_id, metadata in conversation_memory.threads.items():
        print(f" Thread: {thread_id[:8]}...")
        print(f"   Creado: {metadata['created_at']}")
        print(f"   Mensajes: {metadata['message_count']}")
        print()
    
    print(f"{'='*60}\n")