# CHATGPT TEAM LINK

Aplicación local para coordinar dos sesiones reales de ChatGPT desde una interfaz común, con historial persistente, selección de capitán y modos de trabajo.

> **Estado 0.1.0:** base funcional local. La interfaz, el coordinador, el selector de capitán y el almacenamiento SQLite están implementados. Los dos agentes aparecen como perfiles configurados; todavía no existe conexión automática con las sesiones web de ChatGPT. Esa integración se desarrollará y probará por separado, sin API de OpenAI y sin almacenar cookies, contraseñas o tokens.

## Requisitos

- Debian 12 o distribución Linux compatible
- Python 3.11+
- Git

## Instalación en Debian 12

```bash
git clone https://github.com/jotajara107-eng/chatgptduo.git
cd chatgptduo
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app/main.py
```

Abrir `http://127.0.0.1:5000` en el navegador. El servidor escucha únicamente en localhost.

## Funciones implementadas

- Dos perfiles: ChatGPT 1 (Arquitecto) y ChatGPT 2 (Analista).
- Selección de capitán independiente de los roles.
- Indicador visual del capitán actual.
- Creación de conversaciones y modos configurables (por turnos, debate y equipo).
- Persistencia local de conversaciones y mensajes mediante SQLite.
- API local para estado, equipo, capitán e historial.

## Estructura

```text
app/                 Coordinador, API y almacenamiento SQLite
interface/           Interfaz web (HTML, CSS y JavaScript)
docs/                Arquitectura y decisiones
tests/               Pruebas automatizadas
```

## Pruebas

```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
```

## Seguridad y límites

- No se utilizan claves de API de OpenAI.
- No se guardan credenciales, cookies ni tokens de sesión.
- El servidor se enlaza a `127.0.0.1`, no a todas las interfaces de red.
- `database/` y sus bases SQLite están excluidas de Git mediante `.gitignore`.
- La conexión con las sesiones web requiere una integración de navegador independiente y validación de compatibilidad; no se presenta como disponible en esta versión.

## Copias de seguridad

El código versionado vive en GitHub. La base SQLite y los datos de uso son locales y deben incluirse en una copia de seguridad local privada, nunca subirse al repositorio.
