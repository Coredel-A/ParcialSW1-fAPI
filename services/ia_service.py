import json
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
_MODEL = "llama-3.3-70b-versatile"


async def procesar_consulta(request) -> dict:
    modo = getattr(request, "modo", None)

    if modo == "editar":
        prompt = f"""Eres un experto en modelado de procesos empresariales UML.
El usuario quiere MODIFICAR un diagrama de actividad con swimlanes que YA EXISTE.
El diagrama actual completo (swimlanes, nodos y conexiones) viene en el contexto.

{f'{request.contexto}' if request.contexto else ''}

Instrucción del usuario: "{request.texto}"

REGLAS ESTRICTAS (muy importante, no las ignores):
1. Debes devolver el diagrama COMPLETO resultante de aplicar la instrucción, no solo los
   elementos nuevos o los que cambiaron.
2. Conserva TODOS los elementos del diagrama actual (swimlanes, inicio, actividades,
   decisiones, fin) que no tengan relación con la instrucción del usuario. No los omitas.
3. Solo agrega, elimina o modifica los elementos que la instrucción pida explícitamente.
4. Nunca devuelvas menos elementos que el diagrama actual, salvo que la instrucción pida
   explícitamente eliminar algo.
5. Reutiliza los mismos "id" de los elementos existentes que conserves; solo genera ids
   nuevos para elementos que agregues.
6. Usa EXACTAMENTE los mismos nombres de swimlanes del diagrama actual, salvo que la
   instrucción pida agregar uno nuevo.

Responde SOLO con JSON válido, sin texto adicional ni backticks, con este formato:
{{
  "elementos": [
    {{"id": "e1", "tipo": "inicio", "nombre": "Inicio", "swimlane": "Sistema", "orden": 1}},
    {{"id": "e2", "tipo": "accion", "nombre": "Nombre actividad", "swimlane": "Actor responsable", "orden": 2}},
    {{"id": "e3", "tipo": "decision", "nombre": "¿Condición?", "swimlane": "Actor", "orden": 3}},
    {{"id": "e4", "tipo": "fin", "nombre": "Fin", "swimlane": "Sistema", "orden": 4}}
  ],
  "swimlanes": ["Sistema", "Actor1", "Actor2"],
  "descripcion": "Descripción breve del diagrama resultante"
}}

Tipos válidos: inicio, accion, decision, fin, fork, join"""
    else:
        prompt = f"""Eres un experto en modelado de procesos empresariales UML.
El usuario describe un proceso y debes generar elementos para un
diagrama de actividad con swimlanes.

Proceso: "{request.texto}"
{f'Contexto: {request.contexto}' if request.contexto else ''}

Responde SOLO con JSON válido, sin texto adicional ni backticks:
{{
  "elementos": [
    {{"id": "e1", "tipo": "inicio", "nombre": "Inicio", "swimlane": "Sistema", "orden": 1}},
    {{"id": "e2", "tipo": "accion", "nombre": "Nombre actividad", "swimlane": "Actor responsable", "orden": 2}},
    {{"id": "e3", "tipo": "decision", "nombre": "¿Condición?", "swimlane": "Actor", "orden": 3}},
    {{"id": "e4", "tipo": "fin", "nombre": "Fin", "swimlane": "Sistema", "orden": 4}}
  ],
  "swimlanes": ["Sistema", "Actor1", "Actor2"],
  "descripcion": "Descripción breve del proceso"
}}

Tipos válidos: inicio, accion, decision, fin, fork, join
Genera entre 5 y 8 elementos. Swimlanes = departamentos o actores reales del proceso."""

    response = _client.chat.completions.create(model=_MODEL, messages=[{"role": "user", "content": prompt}])
    text = response.choices[0].message.content.strip()

    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    return json.loads(text.strip())


async def sugerir_campos_formulario(descripcion_actividad: str) -> dict:
    prompt = f"""Eres un experto en diseño de formularios empresariales.
Dada la descripción de una actividad empresarial, sugiere los campos necesarios para un formulario.

Actividad: "{descripcion_actividad}"

Responde SOLO con JSON válido, sin texto adicional ni backticks:
{{
  "campos": [
    {{"nombre": "nombre_campo", "etiqueta": "Etiqueta visible", "tipo": "text", "requerido": true, "placeholder": "Texto de ejemplo"}},
    {{"nombre": "otro_campo", "etiqueta": "Opciones posibles", "tipo": "select", "requerido": false, "opciones": ["Opción A", "Opción B"]}}
  ]
}}

El campo "tipo" debe ser EXACTAMENTE uno de estos valores (en inglés y minúsculas, sin excepción):
"text" (texto corto), "textarea" (texto largo), "number" (número), "date" (fecha),
"select" (lista de opciones), "checkbox" (casilla sí/no), "file" (archivo).
No inventes otros valores de "tipo" ni los traduzcas al español.
Si el tipo es "select", incluye SIEMPRE un arreglo "opciones" con 2 a 6 opciones de texto relevantes.
Genera entre 3 y 8 campos relevantes para la actividad descrita."""

    response = _client.chat.completions.create(model=_MODEL, messages=[{"role": "user", "content": prompt}])
    text = response.choices[0].message.content.strip()

    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    return json.loads(text.strip())


async def audio_a_formulario(audio_bytes: bytes, filename: str) -> dict:
    transcripcion = _client.audio.transcriptions.create(
        model="whisper-large-v3",
        file=(filename, audio_bytes, "audio/webm"),
        language="es"
    )
    text = transcripcion.text if hasattr(transcripcion, 'text') else str(transcripcion)
    text = text.encode('utf-8', errors='ignore').decode('utf-8')
    campos = await sugerir_campos_formulario(text)
    return {"transcripcion": text, "campos": campos.get("campos", [])}


async def extraer_datos_formulario(descripcion: str, campos: list) -> dict:
    campos_str = json.dumps(campos, ensure_ascii=False)
    prompt = f"""Eres un asistente que ayuda a llenar formularios empresariales a partir de una
descripción en lenguaje natural que da el usuario.

Descripción del usuario: "{descripcion}"

Campos del formulario (id, etiqueta, tipo y opciones si aplica):
{campos_str}

Extrae del texto los valores que correspondan a cada campo. Reglas:
- Si el tipo es "SELECT", el valor debe ser EXACTAMENTE una de las opciones dadas.
- Si el tipo es "CHECKBOX", el valor debe ser true o false.
- Si el tipo es "DATE", usa formato "YYYY-MM-DD".
- Si el tipo es "NUMBER", usa solo dígitos (sin texto).
- Si no puedes inferir con confianza el valor de un campo, NO lo incluyas en la respuesta.

Responde SOLO con JSON válido, sin texto adicional ni backticks:
{{
  "datos": {{ "id_del_campo": "valor" }}
}}"""

    response = _client.chat.completions.create(model=_MODEL, messages=[{"role": "user", "content": prompt}])
    text = response.choices[0].message.content.strip()

    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    return json.loads(text.strip())


async def recomendar_politica(descripcion_tramite: str, politicas_disponibles: list) -> dict:
    politicas_str = json.dumps(politicas_disponibles, ensure_ascii=False)
    prompt = f"""Eres un experto en gestión de trámites y políticas empresariales.
Dado un trámite y una lista de políticas disponibles, determina cuál política es la más adecuada.

Trámite: "{descripcion_tramite}"

Políticas disponibles:
{politicas_str}

Responde SOLO con JSON válido, sin texto adicional ni backticks:
{{
  "politica_id": "id_de_la_politica",
  "politica_nombre": "Nombre de la política",
  "confianza": 0.95,
  "razon": "Explicación breve de por qué esta política es la más adecuada"
}}

El campo "confianza" debe ser un número entre 0.0 y 1.0."""

    response = _client.chat.completions.create(model=_MODEL, messages=[{"role": "user", "content": prompt}])
    text = response.choices[0].message.content.strip()

    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    return json.loads(text.strip())
