# Arquitectura inicial

## Componentes

1. **Interfaz web local:** presenta el equipo, permite seleccionar capitán y gestiona conversaciones.
2. **Coordinador:** mantiene los roles de los perfiles y el capitán seleccionado. Los roles no cambian al cambiar el capitán.
3. **API Flask:** expone operaciones locales para estado, equipo, conversaciones, mensajes y tareas.
4. **SQLite:** almacena conversaciones, mensajes y cola de tareas en el equipo del usuario.
5. **GitHub:** conserva código y documentación versionados; no es el bus de mensajes en tiempo real.

## Perfiles

- `chatgpt_1`: Arquitecto.
- `chatgpt_2`: Analista.

La selección de capitán es independiente y se puede cambiar en cualquier momento. En esta versión el capitán es estado en memoria del servidor; cada conversación guarda también el capitán elegido al crearla.

## Cola de tareas (Hito 2.1)

Cada tarea pertenece a una conversación y se asigna a un único agente (`chatgpt_1` o `chatgpt_2`). Los estados posibles son:

- `pending`: pendiente de reclamación.
- `in_progress`: reclamada por el agente asignado.
- `completed`: resultado registrado.
- `failed`: el agente comunicó que no pudo completarla.

La reclamación se realiza mediante una actualización condicional dentro de una transacción SQLite `BEGIN IMMEDIATE`. Esto evita que dos procesos reclamen simultáneamente la misma tarea. Solo el agente asignado puede reclamarla y solo el agente que la reclamó puede finalizarla.

La cola es supervisada: almacenar y asignar una tarea no significa que el sistema la haya enviado automáticamente a una sesión de ChatGPT. El envío automatizado se desarrollará después, con confirmación visible y pruebas del puente del navegador.

## API de tareas

- `POST /api/conversations/<id>/tasks`: crear una tarea.
- `GET /api/conversations/<id>/tasks`: listar tareas de una conversación.
- `GET /api/agents/<agent_id>/tasks`: listar tareas asignadas a un agente. Admite `?status=pending`.
- `POST /api/tasks/<id>/claim`: reclamar una tarea.
- `POST /api/tasks/<id>/complete`: registrar el resultado.
- `POST /api/tasks/<id>/fail`: registrar un fallo.

## Modos previstos

- `sequential`: intervención por turnos.
- `debate`: propuesta y revisión alternadas.
- `team`: reparto de tareas y síntesis.

Los modos se guardan en la conversación, pero el motor de turnos y la conexión real a las sesiones todavía no están implementados.

## Seguridad y límites

- No se almacenan contraseñas, cookies ni tokens.
- El servidor Flask escucha únicamente en `127.0.0.1`.
- Los resultados y tareas se guardan localmente en SQLite y no se publican en GitHub.
- La cola no simula respuestas de los agentes.

## Próxima fase

Añadir una interfaz para crear, consultar y revisar tareas, y después diseñar un adaptador de navegador que trabaje con sesiones iniciadas manualmente por el usuario.
