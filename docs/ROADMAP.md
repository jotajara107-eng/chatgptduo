# Hoja de ruta

## Hitos completados

- [x] 0.1.0 — Estructura inicial, servidor local, perfiles, interfaz y persistencia SQLite.
- [x] 0.2.0-H2.1 — Cola SQLite de tareas, asignación por agente, reclamación exclusiva y registro de resultados mediante API.
- [x] 0.2.0-H2.2 — Interfaz para crear, asignar, revisar, reclamar y completar tareas.
- [x] 0.2.0-H2.3.1 — Recepción de tareas pendientes en la extensión, separada por perfil normal e incógnito.
- [x] 0.2.0-H2.3.2 — Preparación supervisada de instrucciones en el cuadro de ChatGPT de la sesión correspondiente.
- [x] 0.2.0-H2.4.1 — Memoria persistente de proyectos e historial de eventos por conversación.
- [x] 0.2.0-H2.4.2 — Planificador persistente del Capitán, dependencias, liberación de tareas y propagación de fallos. Validado con 34 pruebas.

## Próximos hitos

- [ ] 0.2.0-H2.5 — Captura controlada de respuestas de las sesiones y registro automático de resultados, con protección contra duplicados.
- [ ] 0.3.0 — Motor de turnos supervisado y coordinación continua del equipo.
- [ ] 0.4.0 — Supervisión, recuperación ante fallos y control de concurrencia en la integración real del navegador.
- [ ] 0.5.0 — Prototipo de coordinación ampliable a más agentes y reparto paralelo de trabajo.
- [ ] 1.0.0 — Versión estable tras validar la integración real, la recuperación y sus limitaciones.

## Capacidades implementadas

- Persistencia local de conversaciones, tareas, proyectos, planes y eventos mediante SQLite.
- Asignación de tareas a `chatgpt_1` y `chatgpt_2`.
- Reclamación exclusiva de tareas.
- Interfaz web para gestionar el trabajo.
- Extensión de navegador con perfiles separados para Chrome normal e incógnito.
- Recepción de tareas pendientes en cada perfil.
- Preparación supervisada de instrucciones en ChatGPT.
- Planes con dependencias, validación de ciclos y liberación automática de tareas desbloqueadas.
- Registro de fallos de tareas y bloqueo de las dependencias del plan fallido.

## Límites actuales

- La extensión prepara las instrucciones, pero el usuario sigue pulsando manualmente Enviar.
- La captura y el registro automático de respuestas todavía no están implementados.
- El planificador valida y ejecuta la estructura de un plan; el razonamiento y la división inteligente del proyecto corresponden al agente Capitán.
- La coordinación depende de las sesiones reales iniciadas por el usuario y de la disponibilidad del navegador.
- No se utilizan API de pago ni se almacenan contraseñas, cookies o tokens.
