# MEMORY — Gym Tracker

## Estado actual
- Spec 001 (fase 1) aprobada. T1 a T5 completadas; T6 no iniciada.
- Python 3.15.0 funciona: todas las dependencias instalaron con wheels para 3.15.
  No se usó el respaldo de Python 3.13/3.14.
- `.venv` creado en la raíz; dependencias en `requirements.txt` (sin versiones fijas).
- `app/main.py`: `create_app(db_path=None, today_provider=None)` arma la app,
  monta `/static`, inicializa la base y define las rutas. Sin argumentos usa
  `data/gym.db`; `today_provider` por defecto es `date.today` y las rutas lo
  llaman en vez de usar `date.today()` directamente. La app se ejecuta con
  `.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory`.
- `app/repository.py`: consultas SQL de ejercicios y de plantillas (versiones,
  ítems, conteos y guardado transaccional), con traducción de errores de SQLite
  a mensajes en español.
- `app/schema.sql` define las 5 tablas y sus restricciones.
- `app/db.py`: `connect(path)` activa `PRAGMA foreign_keys = ON` en cada conexión;
  `init_db(path)` crea las tablas si faltan y fija `PRAGMA user_version = 1`.
- `app/logic/dates.py`: `week_start(day)`.
- `app/logic/validation.py`: `validate_set`, `validate_session_date`,
  `validate_template_items` y `normalize_exercise_name`.
- `app/logic/templates.py`: `resolve_version(versions, weekday, day)`.
- Plantillas HTML: `base.html`, `index.html`, `exercises.html`, `templates.html`
  y `template_edit.html`; CSS en `app/static/style.css`.
- `pytest`: 133 pruebas en verde (1 advertencia conocida de Starlette/httpx).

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

- T5: `/templates` muestra los 7 días con estado y fecha de vigencia;
  `/templates/{weekday}` edita el día. El guardado usa `valid_from` igual a la
  fecha inyectada. Si ya hay versión de ese día con esa fecha, se reemplaza su
  contenido; si el contenido es idéntico a la versión vigente, no se escribe
  nada y se avisa "Sin cambios".
- La comparación de "sin cambios" usa la lista ordenada de
  `(exercise_id, planned_sets, planned_reps)` y el estado de descanso. Cambiar
  solo el orden cuenta como cambio.
- Si se marca "Día de descanso", se ignoran las filas de ejercicios enviadas y
  la versión queda sin ítems. La lista sigue visible (sin JavaScript) y un texto
  aclara que se ignora.
- Un día de entrenamiento sin ejercicios se rechaza; también ejercicios
  repetidos y series/repeticiones que no sean enteros mayores a 0. Los errores
  vuelven a la edición con mensaje y no guardan nada; los valores escritos no se
  conservan tras la redirección.
- Las versiones anteriores y las sesiones no se tocan: solo se actualiza la
  versión de hoy si existe; si no, se inserta una nueva. La fecha se muestra en
  formato `AAAA-MM-DD`.

## Siguiente
- T6: registro de sesión.
