# Arquitectura inicial

## Componentes

1. **Interfaz web local:** presenta el equipo, permite seleccionar capitán y gestiona conversaciones.
2. **Coordinador:** mantiene los roles de los perfiles y el capitán seleccionado. Los roles no cambian al cambiar el capitán.
3. **API Flask:** expone operaciones locales para estado, equipo, conversaciones y mensajes.
4. **SQLite:** almacena conversaciones y mensajes en el equipo del usuario.
5. **GitHub:** conserva código y documentación versionados; no es el bus de mensajes en tiempo real.

## Perfiles

- `chatgpt_1`: Arquitecto.
- `chatgpt_2`: Analista.

La selección de capitán es independiente y se puede cambiar en cualquier momento. En esta versión el capitán es estado en memoria del servidor; cada conversación guarda también el capitán elegido al crearla.

## Modos previstos

- `sequential`: intervención por turnos.
- `debate`: propuesta y revisión alternadas.
- `team`: reparto de tareas y síntesis.

Los modos se guardan en la conversación, pero el motor de turnos y la conexión real a las sesiones todavía no están implementados.

## Próxima fase

Diseñar un adaptador de navegador que trabaje con sesiones abiertas manualmente por el usuario, con confirmación visible, sin extraer ni persistir credenciales y con límites de turnos. Evaluar primero la viabilidad y estabilidad de la interfaz web antes de automatizar acciones.
