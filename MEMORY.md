# MEMORY — Gym Tracker

## Estado actual
- Spec 001 (fase 1) aprobada. T1 a T4 completadas; T5 no iniciada.
- Python 3.15.0 funciona: todas las dependencias instalaron con wheels para 3.15.
  No se usó el respaldo de Python 3.13/3.14.
- `.venv` creado en la raíz; dependencias en `requirements.txt` (sin versiones fijas).
- `app/main.py`: `create_app(db_path=None)` arma la app, monta `/static`,
  inicializa la base y define las rutas. Sin argumentos usa `data/gym.db`.
  La app se ejecuta con
  `.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory`.
- `app/repository.py`: consultas SQL de ejercicios (listar, crear, renombrar,
  eliminar) y traducción de errores de SQLite a mensajes en español.
- `app/schema.sql` define las 5 tablas y sus restricciones.
- `app/db.py`: `connect(path)` activa `PRAGMA foreign_keys = ON` en cada conexión;
  `init_db(path)` crea las tablas si faltan y fija `PRAGMA user_version = 1`.
- `app/logic/dates.py`: `week_start(day)`.
- `app/logic/validation.py`: `validate_set`, `validate_session_date`,
  `validate_template_items` y `normalize_exercise_name`.
- `app/logic/templates.py`: `resolve_version(versions, weekday, day)`.
- Plantillas: `base.html`, `index.html` y `exercises.html`; CSS en
  `app/static/style.css`.
- `pytest`: 112 pruebas en verde.

## Decisiones
- `pytest.ini` agrega la raíz al `pythonpath` para importar `app` al correr `pytest`.
- Starlette 1.10 avisa que `httpx` está deprecado para su TestClient
  (sugiere `httpx2`). Es solo una advertencia; no se cambió la dependencia
  porque el plan fija `httpx`.
- No hay `app` global: se usa `create_app` como fábrica para que importar el
  módulo no cree `data/gym.db`. Las pruebas pasan siempre una base temporal.
- `create_app()` resuelve `DEFAULT_DB_PATH` al llamarse, no al importar, para
  que la fábrica funcione sin argumentos y las pruebas puedan sustituir la ruta
  sin tocar `data/`.
- `normalize_exercise_name` recorta espacios de los extremos, colapsa espacios
  internos y usa minúsculas solo para `name_key`. Los acentos se conservan:
  "Sentadilla" y "Sentádilla" son nombres distintos.
- La base garantiza la unicidad de `name_key`; la app normaliza antes de guardar.
- Los POST responden con redirección 303 a `/exercises` y el mensaje de éxito o
  error viaja como parámetro de consulta; así recargar no repite la acción.
- `repository.py` traduce `sqlite3.IntegrityError` a mensajes claros de nombre
  duplicado o ejercicio en uso.
- No se agregó JavaScript: eliminar no pide confirmación y se apoya en el POST.
- El CSS es de una sola columna, con ancho máximo de 40 rem y textos largos que
  se cortan con `overflow-wrap: anywhere`. La verificación visual a 360 px
  queda para T10.
- `init_db` es idempotente y las pruebas de base usan `tmp_path`; nunca tocan
  `data/`.
- Las claves foráneas de `template_item.template_version_id` y
  `session_set.session_id` usan el comportamiento por defecto (NO ACTION),
  porque el plan solo pide `ON DELETE RESTRICT` para `exercise_id`.

## Siguiente
- T5: plantillas por día con versiones.
