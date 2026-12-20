# Arquitectura de CHATGPT TEAM LINK

## Objetivo

Coordinar dos sesiones reales de ChatGPT desde una aplicación local, permitiendo repartir trabajo, supervisar tareas, conservar el contexto de los proyectos y gestionar dependencias.

La aplicación no utiliza la API de OpenAI. Las sesiones de ChatGPT se inician manualmente por el usuario en el navegador.

## Componentes

1. **Interfaz web local:** presenta el equipo, conversaciones, proyectos y gestión de tareas.
2. **Coordinador:** mantiene los perfiles y la selección del Capitán.
3. **API Flask:** expone operaciones locales para equipo, conversaciones, tareas, proyectos, eventos y planes.
4. **SQLite:** almacena conversaciones, mensajes, tareas, memoria de proyectos, eventos y planes.
5. **Extensión de navegador:** identifica cada perfil, consulta sus tareas y prepara instrucciones en la sesión de ChatGPT correspondiente.
6. **GitHub:** conserva código y documentación versionados; no es el bus de mensajes en tiempo real.

## Perfiles y sesiones

- `chatgpt_1`: Arquitecto y Capitán operativo.
- `chatgpt_2`: Analista.

Configuración probada:

- Chrome incógnito → ChatGPT 1.
- Chrome normal → ChatGPT 2.

La extensión separa el almacenamiento de ambos contextos del navegador. El usuario debe iniciar sesión manualmente en cada perfil.

## Cola de tareas

Cada tarea pertenece a una conversación y se asigna a un único agente (`chatgpt_1` o `chatgpt_2`).

Estados:

- `pending`: pendiente de reclamación.
- `in_progress`: reclamada por el agente asignado.
- `completed`: resultado registrado.
- `failed`: el agente comunicó que no pudo completarla.

La reclamación se realiza mediante una actualización condicional dentro de una transacción SQLite `BEGIN IMMEDIATE`. Esto evita que dos procesos reclamen simultáneamente la misma tarea. Solo el agente asignado puede reclamarla y solo el agente que la reclamó puede finalizarla.

## Extensión de navegador

La extensión Manifest V3:

- Detecta la carga de páginas de ChatGPT.
- Mantiene una identidad de agente independiente para Chrome normal e incógnito.
- Consulta periódicamente las tareas pendientes del agente.
- Muestra las tareas disponibles en el popup.
- Permite reclamar una tarea.
- Puede preparar la instrucción reclamada en el cuadro de escritura de ChatGPT.

**Límite actual:** preparar una instrucción no equivale a enviarla. El usuario revisa el contenido y pulsa manualmente Enviar. La captura automática de respuestas y su publicación en la aplicación todavía no están implementadas.

La extensión no lee cookies ni almacena credenciales.

## Planificador del Capitán (Hito 2.4.2)

El módulo `app/planner.py` gestiona planes persistentes y sus dependencias.

Tablas principales:

- `plans`: información y estado general del plan.
- `plan_tasks`: tareas lógicas del plan, sus agentes y su estado.
- `plan_dependencies`: relaciones de dependencia entre tareas.
- `plan_failures`: registro del fallo que invalida un plan.

Funcionamiento:

1. El Capitán razona sobre el proyecto y propone un plan con tareas, responsables e instrucciones.
2. El planificador valida los datos, las referencias y las dependencias.
3. Se rechazan dependencias circulares y referencias inválidas.
4. Las tareas sin dependencias se incorporan inicialmente a la cola SQLite.
5. Cuando una tarea termina correctamente, el planificador comprueba qué tareas ya tienen todas sus dependencias completadas y las incorpora a la cola.
6. Si una tarea falla, el plan queda marcado como fallido y no se liberan sus tareas dependientes.
7. Las operaciones de sincronización protegen contra liberaciones duplicadas.

El planificador no sustituye el razonamiento del modelo: valida y ejecuta el plan propuesto por el Capitán.

La información de fallo del plan se obtiene de `plan_failures`; el estado `failed` se presenta al consultar el plan sin modificar el conjunto original de estados permitido en `plans.status`.

## Memoria persistente del proyecto (Hito 2.4.1)

El módulo `app/project_memory.py` conserva información estructurada por conversación:

- Nombre y objetivo del proyecto.
- Requisitos.
- Entregable esperado.
- Criterios de aceptación.
- Estado del proyecto.

También registra eventos con actor, tipo, datos y fecha. Esta información persiste en SQLite y puede consultarse mediante la API.

## API principal

### Conversaciones y tareas

- `POST /api/conversations/<id>/tasks`: crear una tarea.
- `GET /api/conversations/<id>/tasks`: listar tareas de una conversación.
- `GET /api/agents/<agent_id>/tasks`: listar tareas de un agente.
- `POST /api/tasks/<id>/claim`: reclamar una tarea.
- `POST /api/tasks/<id>/complete`: registrar el resultado.
- `POST /api/tasks/<id>/fail`: registrar un fallo.

### Proyectos y eventos

- `GET /api/conversations/<id>/project`: consultar la ficha del proyecto.
- `PUT /api/conversations/<id>/project`: crear o actualizar la ficha.
- `PATCH /api/conversations/<id>/project/status`: cambiar el estado.
- `GET /api/conversations/<id>/events`: consultar eventos.
- `POST /api/conversations/<id>/events`: registrar un evento.

### Planes

- `POST /api/conversations/<id>/plans`: crear un plan validado.
- `GET /api/plans/<id>`: consultar el plan y sus tareas.

## Modos previstos

- `sequential`: intervención por turnos.
- `debate`: propuesta y revisión alternadas.
- `team`: reparto de tareas y síntesis.

El motor completo de turnos y la captura automática de respuestas todavía están pendientes.

## Seguridad y límites

- El servidor Flask escucha únicamente en `127.0.0.1`.
- No se almacenan contraseñas, cookies ni tokens.
- Los datos operativos permanecen en SQLite local y no se publican en GitHub.
- La extensión trabaja con sesiones iniciadas manualmente por el usuario.
- La automatización de la interfaz depende de la estructura cambiante de ChatGPT y debe considerarse una integración susceptible a cambios.
- La cola y el planificador no inventan respuestas de los agentes.

## Próxima fase

Implementar la captura controlada de respuestas de las sesiones, su asociación inequívoca con la tarea correspondiente y el registro de resultados en el coordinador, manteniendo controles contra duplicados y errores.
