# Ruta Patrimonial Quito
Proyecto académico — Equipo 4, Semillero IA.

**Integrantes:** 
- Cabello Crespin Paula Romina
- Peñafiel del Rosario Gabriel Alejandro
- Ruiz Jara Jenniffer Michelle
- Viteri Barahona Arturo Alejandro

**Video (máximo 10 minutos):** https://1drv.ms/f/c/86ff5a1305eeef89/IgBtGWglQSktRLSyicNW9W7PAYqxSM9xgwzFa_KMgHZh_4g?e=hYfkoV

## Instalación
Python 3.11 recomendado. Desde la carpeta del repositorio:
```bash
python -m venv .venv
```
Windows PowerShell: `.venv\Scripts\Activate.ps1` (si está bloqueado, usar directamente `.venv\Scripts\python.exe`). Linux/macOS: `source .venv/bin/activate`.
```bash
python -m pip install -r requirements.txt
```
Copiar `.env.example` a `.env`, obtener una clave en https://aistudio.google.com/apikey y asignarla a GOOGLE_API_KEY. Nunca publicar `.env`. Los modelos son los del enunciado; si la cuenta no tiene acceso, configurar identificadores compatibles en `.env`.
```bash
python -m streamlit run app.py
```
Abrir http://localhost:8501. Internet requerido para Gemini y teselas del mapa; el grafo se carga localmente. La primera indexación puede tardar.

## Arquitectura
```mermaid
graph TD
 U[Streamlit] --> O[Orquestador LangChain + Gemini + InMemorySaver]
 O --> N[Normativa Chroma]
 O --> L[Lugares Chroma]
 O --> R[Tool rutas: Dijkstra + orientación]
 O --> A[Registro TXT]
 U --> V[Gemini visión]
 V --> O
 R --> M[Folium HTML]
```
Normativa: un documento por sección numerada, recuperación top 4 y respuesta con fuente. Lugares: una ficha por chunk, coordenadas en metadata, distancia coseno transformada a similitud 1-distancia. Orquestador: create_agent, thread_id por sesión, prompt de rol/tarea/formato/restricciones y ejemplo JSON. Visión identifica placas y acción registra tras confirmación. No es una reserva comercial real.

## Algoritmo
Dijkstra calcula distancias mínimas entre nodos cercanos de los lugares. La búsqueda exhaustiva enumera secuencias factibles de hasta ocho candidatos; prioriza lugares solicitados y luego maximiza suma de similitudes. La alternativa voraz elige mayor interés por minuto incremental. La interfaz muestra ambas puntuaciones y si la voraz cumple almuerzo. Se aplican duraciones y tarifas de guía, horarios interpretables, máximo dos museos grandes consecutivos, tiempo disponible y exclusiones. La exactitud es respecto al subconjunto y reglas implementadas, no a todos los atractivos.

## Experimentos para completar con ejecución real
En la barra lateral ejecutar Comparar top_k. Registrar resultados de k=2 y k=5, analizar error ortográfico `compania de jesuz`, comparar recuperación y ambigüedad. k=5 permite mostrar alternativas, k=2 reduce contexto; no se ha medido cuál funciona mejor. Temperatura 0 busca consistencia, no garantiza determinismo. El modelo Flash Lite se elige por latencia/costo. Medir tokens de entrada y salida con usage_metadata y multiplicar por tarifas vigentes del modelo por millón de tokens; no se afirma un costo medido. Aproximación de contexto: 57 366 bytes de fichas y 9 137 212 bytes de grafo; a 4 bytes/token serían unos 14 mil y 2,28 millones de tokens respectivamente (estimación, no tokenización real). RAG evita enviar todos esos datos.

## Demostración
1. «Estoy en Plaza Grande, miércoles 16 de diciembre de 2026 a las 10:00, tengo 4 horas, me gusta historia colonial y arte religioso, quiero comida típica, no teatros».
2. Adjuntar imagen de `imagenes/` y pedir agregar el lugar.
3. Preguntar si se permite flash y por el mejor hotel; repetir itinerario lunes 14; indicar movilidad reducida.
4. Solicitar reserva sin número de personas; completar con datos ficticios y confirmar.
5. Mostrar mapa, comparación y experimentos. Grabar a todos los integrantes (arquitectura 1 min, demo 4 min, controles 2 min, resultados 1 min).

## Limitaciones y estado
Prototipo pendiente de prueba integral con API Gemini y dependencias instaladas. El Panecillo se excluye explícitamente porque el tramo taxi aún no está implementado. Horarios libres complejos, feriados y horarios sin día verificable se excluyen o pueden requerir revisión manual; no hay verificación en vivo. La pendiente se aproxima por nombres de zonas, no por elevación. Accesibilidad no certificada. Tarifas referenciales por adulto, sin descuentos automáticos. No se incluye Phoenix ni evaluación LLM-as-Judge. Completar video, integrantes y experimentos antes de entregar. Datos originales conservados. No publicar registros ni claves.
