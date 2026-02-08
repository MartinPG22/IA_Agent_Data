"""
 Agent Loop con LangChain - Procesador de archivo 
Punto de entrada principal de la aplicación
"""
import os
from agents import run_agent

def main():
    """
    Función principal interactiva
    Pide al usuario la ruta del archivo  y la query a ejecutar
    """
    print("=" * 60)
    print(" AGENT LOOP - PROCESADOR DE archivo ")
    print("=" * 60)
    print()
    
    # =====================================================
    # 1️. Solicitar ruta del archivo
    # =====================================================
    while True:
        print(" Ingresa la ruta del archivo:")
        print("   (Puedes usar rutas relativas o absolutas)")
        print("   Ejemplo: datos/ejemplo_empleados.csv")
        print("   Presiona ENTER para omitir y hacer consultas sin archivo")
        print()
        
        file_path = input("Ruta del archivo: ").strip()
        
        # Permitir continuar sin archivo
        if not file_path:
            print("\n  Continuando sin archivo. Solo consultas generales disponibles.\n")
            file_path = None
            break
        
        # Verificar si el archivo existe
        if os.path.exists(file_path):
            print(f"\n archivo  encontrado: {file_path}\n")
            break
        else:
            print(f"\n Error: El archivo '{file_path}' no existe.")
            print("   Verifica la ruta e intenta nuevamente.\n")
    
    # =====================================================
    #  2️. Preguntar por el schema
    # =====================================================
    schema_path = None
    if file_path:  # Solo preguntar si hay archivo cargado
        print("=" * 60)
        print(" CONFIGURACIÓN DE SCHEMA")
        print("=" * 60)
        print()
        print("¿Deseas usar un archivo de schema para mapeo de columnas?")
        print("(Útil para comparar/corregir datos entre archivos)")
        print()
        
        while True:
            use_schema = input("¿Usar schema? (si/no): ").strip().lower()
            
            if use_schema in ['no', 'n']:
                print("\nContinuando sin schema.\n")
                schema_path = None
                break
            elif use_schema in ['si', 'sí', 's', 'yes', 'y']:
                # Solicitar ruta del schema
                while True:
                    print("\n Ingresa la ruta del archivo schema:")
                    print("   (Ejemplo: tools/schema.json)")
                    print("   Presiona ENTER para usar la ruta por defecto (tools/schema.json)")
                    print()
                    
                    schema_input = input("Ruta del schema: ").strip()
                    
                    # Usar ruta por defecto si está vacío
                    if not schema_input:
                        schema_path = "tools/schema.json"
                        print(f"\nUsando ruta por defecto: {schema_path}\n")
                        break
                    
                    schema_path = schema_input
                    print(f"\nSchema configurado: {schema_path}\n")
                    break
                break
            else:
                print("  Por favor responde 'si' o 'no'\n")
    
    # =====================================================
    # 3️. Loop de consultas
    # =====================================================
    print("=" * 60)
    print(" MODO INTERACTIVO")
    print("=" * 60)
    print()
    print("Puedes hacer preguntas como:")
    print("  • ¿Qué información tienes del archivo?")
    print("  • ¿Cuál es el promedio de ingresos?")
    print("  • Analiza las columnas de fecha")
    print("  • Calcula 25 * 8 + 100")
    print("  • ¿Qué es Python?")
    if schema_path:
        print("  • Compara con otro archivo y corrige diferencias")
    print()
    print("Escribe 'salir', 'exit' o 'quit' para terminar")
    print("Escribe 'cambiar archivo' para cargar otro archivo")
    print("=" * 60)
    print()
    
    MAX_TOTAL_ITERATIONS = 10  # Límite global de iteraciones

    state = None
    thread_id = None
    total_iterations = 0

    while True:
        # Solicitar query
        query = input(" Tu pregunta: ").strip()
        
        # Comandos especiales
        if query.lower() in ['salir', 'exit', 'quit', 'q']:
            print("\n ¡Hasta luego!\n")
            break

        if query.lower() in ['cambiar archivo', 'cambiar', 'nuevo archivo']:
            print("\n Reiniciando para cargar nuevo archivo...\n")
            main()  # Reinicia recursivamente
            break
        
        if not query:
            print("  Por favor ingresa una pregunta.\n")
            continue
        
        # Ejecutar el agente
        print()
        try:
            print("Total de iteraciones hasta ahora:", total_iterations)
            
            # Si el límite se superó, ejecuta con estado limpio
            if total_iterations >= MAX_TOTAL_ITERATIONS:
                print(f"\n  Límite de iteraciones alcanzado ({MAX_TOTAL_ITERATIONS}). Estado reiniciado para esta query.\n")
                state = None
                thread_id = None
                total_iterations = 0

            #  Ejecutar agente (sin resume_value inicialmente)
            if state is None:
                print(" Primera consulta - Estado nuevo\n")
                state, thread_id, interrupted = run_agent(
                    query, 
                    file_path=file_path, 
                    schema_path=schema_path,  #  Pasar schema_path
                    verbose=True, 
                    debug=True
                )
            else:
                print(" Consulta en conversación existente\n")
                state, thread_id, interrupted = run_agent(
                    query,
                    file_path=state.get("file_path"),
                    schema_path=state.get("schema_path"),  #  Mantener schema_path
                    verbose=True,
                    debug=True,
                    thread_id=thread_id
                )

            #  MANEJO DE INTERRUPCIONES (patrón oficial)
            while interrupted:
                print("\n" + "=" * 60)
                print(" EJECUCIÓN PAUSADA - Se requiere información adicional")
                print("=" * 60)
                
                #  Extraer mensaje de la interrupción
                interrupt_action = None
                if state and "__interrupt__" in state:
                    interrupt_data = state["__interrupt__"][0]
                    if hasattr(interrupt_data, 'value') and isinstance(interrupt_data.value, dict):
                        interrupt_action = interrupt_data.value.get("action")
                        message = interrupt_data.value.get("message", "")
                        if message:
                            print(f"\n {message}\n")
                
                # Solicitar input al usuario
                user_response = input(" Tu respuesta: ").strip()
                
                if not user_response:
                    print("  Respuesta vacía. Por favor proporciona la información solicitada.\n")
                    continue
                
                # Comandos para cancelar
                if user_response.lower() in ['cancelar', 'cancel', 'salir', 'exit']:
                    print("\n Operación cancelada por el usuario.\n")
                    interrupted = False
                    break
                
                #  Construir resume_value según el tipo de interrupción
                resume_value = {}
                if interrupt_action == "request_file":
                    resume_value["file_path_2"] = user_response
                elif interrupt_action == "request_schema_choice":
                    resume_value["use_existing_schema"] = user_response
                else:
                    # Caso genérico
                    resume_value["response"] = user_response
                
                #  Reanudar con el valor proporcionado
                print(f"\n  Resumiendo ejecución con: {user_response}\n")
                
                try:
                    state, thread_id, interrupted = run_agent(
                        "",  # No se necesita nueva query
                        file_path=state.get("file_path") if state else file_path,
                        schema_path=state.get("schema_path") if state else schema_path,  # 
                        verbose=True,
                        debug=True,
                        thread_id=thread_id,
                        resume_value=resume_value
                    )
                except Exception as e:
                    print(f"\n Error al resumir: {e}")
                    print("  Volviendo al modo normal...\n")
                    interrupted = False
                    break

            # Suma las iteraciones realizadas en esta query al total
            if state:
                query_iterations = state.get("iteration", 0)
                total_iterations += query_iterations

        except KeyboardInterrupt:
            print("\n\n  Operación cancelada por el usuario.\n")
        except Exception as e:
            print(f"\n Error detectado: {e}")
            print("  Continuando con la siguiente consulta...\n")
        
        print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n Programa terminado por el usuario.\n")
    except Exception as e:
        print(f"\n Error crítico: {e}\n")