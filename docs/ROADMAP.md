# Hoja de ruta

- [x] 0.1.0 — Estructura inicial, servidor local, perfiles, selección de capitán, interfaz y persistencia SQLite.
- [x] 0.2.0-H2.1 — Cola SQLite de tareas, asignación por agente, reclamación exclusiva y registro de resultados mediante API.
- [ ] 0.2.0-H2.2 — Interfaz para crear, asignar, revisar y completar tareas con supervisión manual.
- [ ] 0.3.0 — Motor de turnos supervisado y registro de eventos.
- [ ] 0.4.0 — Estudio y prototipo del puente de navegador para dos sesiones iniciadas manualmente.
- [ ] 0.5.0 — Pruebas de integración, recuperación ante fallos y control de concurrencia.
- [ ] 1.0.0 — Versión estable tras validar la integración real y documentar sus limitaciones.

## Límites actuales

- Las tareas se almacenan localmente en SQLite.
- La asignación y reclamación de tareas se gestionan mediante la API local.
- El usuario supervisa manualmente el trabajo en las sesiones reales de ChatGPT.
- Las respuestas se incorporan al historial únicamente cuando se registran expresamente.
- La interfaz no automatiza el envío ni inventa respuestas de los agentes.
